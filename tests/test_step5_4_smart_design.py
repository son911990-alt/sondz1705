import pytest
from slideforge.smart_content import SmartContentAnalyzer
from slideforge.design_intelligence import IntelligentLayoutEngine, DesignQualityEngine

TEXT='''Du lịch Việt Nam. Năm 2024 có 17,6 triệu lượt khách quốc tế, tăng 39,5%.\n\nNăm 2023 có 12,6 triệu lượt khách.\n\nQuy trình gồm tìm hiểu, lên kế hoạch và gìn giữ.'''

def test_analyzer_rejects_empty_content():
    with pytest.raises(ValueError): SmartContentAnalyzer().analyze('  ')

def test_analyzer_extracts_explicit_topic():
    r=SmartContentAnalyzer().analyze(TEXT,title='Du lịch Việt Nam')
    assert r['topic']=='Du lịch Việt Nam'

def test_analyzer_does_not_invent_numeric_values():
    r=SmartContentAnalyzer().analyze(TEXT)
    assert {x['value'] for x in r['evidence']['numeric_mentions']} >= {'17,6','39,5%','12,6'}
    assert r['source_integrity']['numeric_values_generated'] is False

def test_analyzer_marks_unspecified_audience():
    r=SmartContentAnalyzer().analyze(TEXT)
    assert r['audience']=='unspecified' and r['audience_status']=='not_provided'

def test_analyzer_uses_provided_audience_and_purpose():
    r=SmartContentAnalyzer().analyze(TEXT,audience='Học sinh',purpose='teach')
    assert r['audience']=='Học sinh' and r['purpose']=='teach'

def test_analyzer_detects_chronology_and_process():
    r=SmartContentAnalyzer().analyze(TEXT)
    kinds={x['type'] for x in r['content_groups']}
    assert 'chronology' in kinds and 'process' in kinds

def test_analyzer_proposes_chart_only_with_numeric_evidence():
    r=SmartContentAnalyzer().analyze(TEXT)
    assert any(x['visual']=='chart' for x in r['visual_needs'])

def test_analyzer_falls_back_to_editorial_for_plain_text():
    r=SmartContentAnalyzer().analyze('Một câu chuyện về lòng hiếu khách và sự sẻ chia.')
    assert r['visual_needs'][0]['visual']=='editorial_typography'

def test_layout_engine_selects_content_families_and_variety():
    plan=[{'title':'Mở đầu','full_bleed':True,'image_path':'a'},
          {'title':'Số liệu','chart':{'categories':['A'],'values':[1]}},
          {'title':'Quy trình','steps':['A','B']},
          {'title':'So sánh','comparison':True},
          {'title':'Kết luận','closing':True}]
    r=IntelligentLayoutEngine().choose({},plan)
    families={x['visual_family'] for x in r['slides']}
    assert {'full_bleed_photography','data_visualization','process_diagram','comparison','closing_statement'} <= families
    assert r['layout_diversity']>=3

def test_quality_engine_flags_missing_required_image_and_dense_copy():
    r=DesignQualityEngine().evaluate([{'title':'Dense','text':'word '*100,'layout_id':'L-02','requires_image':True}])
    issues={x['issue'] for x in r['repairs_required']}
    assert {'dense_copy','missing_relevant_image'} <= issues

def test_smart_presentation_engine_builds_story_and_layout_plan():
    from slideforge.design_intelligence import SmartPresentationEngine
    r=SmartPresentationEngine().build_plan(TEXT,title='Du lịch Việt Nam',audience='Học sinh',slide_count=7)
    assert len(r['story_plan'])==7
    assert len(r['layout_plan']['slides'])==7
    assert r['source_integrity']['facts_invented'] is False

def test_orchestrator_exposes_additive_smart_content_entrypoint():
    from slideforge.orchestrator.engine import PipelineOrchestrator
    r=PipelineOrchestrator().run_smart_content(TEXT,title='Du lịch Việt Nam',slide_count=6)
    assert r['engine']=='SLIDEFORGE Smart Presentation Engine'
    assert len(r['story_plan'])==6

def test_data_visualization_requires_paired_source_values():
    from slideforge.design_intelligence import SmartDataVisualization
    r=SmartDataVisualization().recommend({'categories':['A','B'],'values':[4,7]})
    assert r['visual']=='native_chart' and r['editable']=='native_powerpoint_chart'

def test_data_visualization_uses_infographic_without_numeric_data():
    from slideforge.design_intelligence import SmartDataVisualization
    r=SmartDataVisualization().recommend(None,conceptual=True)
    assert r['visual']=='infographic' and 'fabricate' in r['reason']

def test_visual_asset_selector_ranks_relevant_supplied_image():
    from slideforge.design_intelligence import VisualAssetSelector
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]/'assets/user_reference'
    r=VisualAssetSelector().select('văn hóa kiến trúc di sản',root)
    assert r is not None and Path(r['path']).name=='cultural_house.png'

def test_visual_asset_selector_avoids_duplicate_reuse():
    from slideforge.design_intelligence import VisualAssetSelector
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]/'assets/user_reference'
    p=root/'ha_long_bay_cinematic.jpg'
    r=VisualAssetSelector().select('vịnh biển cảnh quan',root,used_paths=[p])
    assert r is not None and Path(r['path']).name!='ha_long_bay_cinematic.jpg'

def test_quality_repair_converts_chart_without_data_to_infographic():
    r,log=DesignQualityEngine().repair([{'title':'Concept','chart':{'categories':[],'values':[]}}])
    assert r[0]['chart'] is None and r[0]['visual_family']=='infographic'
    assert log[0]['repair']=='chart_to_conceptual_infographic'

def test_quality_repair_splits_dense_copy_without_dropping_words():
    text=' '.join([f'Sentence {i} contains source facts.' for i in range(30)])
    r,log=DesignQualityEngine().repair([{'title':'Long','text':text}],max_words=30)
    assert len(r)>1 and ' '.join(x['text'] for x in r).split()==text.split()
    assert log[0]['repair']=='split_dense_copy'

def test_smart_engine_exports_editable_pptx_from_raw_content(tmp_path):
    from slideforge.design_intelligence import SmartPresentationEngine
    from pptx import Presentation
    output=tmp_path/'smart-generated.pptx'
    r=SmartPresentationEngine().export_pptx(TEXT,str(output),title='Du lịch Việt Nam',slide_count=5)
    prs=Presentation(str(output))
    assert len(prs.slides)==5 and sum(len(s.shapes) for s in prs.slides)>0
    assert r['qc']['valid'] and r['click_only_policy']['valid']

def test_orchestrator_full_auto_smart_pptx_entrypoint(tmp_path):
    from slideforge.orchestrator.engine import PipelineOrchestrator
    from pptx import Presentation
    output=tmp_path/'orchestrator-smart.pptx'
    r=PipelineOrchestrator().generate_smart_pptx(TEXT,str(output),title='Du lịch Việt Nam',slide_count=4)
    assert len(Presentation(str(output)).slides)==4
    assert r['runtime_playback']=='NOT_TESTED_IN_MICROSOFT_POWERPOINT'

def test_quality_engine_accepts_complete_chart_dataset():
    r=DesignQualityEngine().evaluate([{'title':'Visitors','chart':{'categories':['2019','2024'],'values':[18,17.6]},'layout_id':'L-06','visual_family':'data_visualization'}])
    assert not any(x['issue']=='chart_without_data' for x in r['repairs_required'])
