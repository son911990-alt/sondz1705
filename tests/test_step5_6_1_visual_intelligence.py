from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from PIL import Image
import json

from slideforge.layout_registry.selection import LayoutSelectionEngine
from slideforge.layout_registry.registry import DEFAULT_REGISTRY
from slideforge.design_intelligence.layout_engine import IntelligentLayoutEngine
from slideforge.design_intelligence.visual_assets import VisualAssetSelector
from slideforge.pptx_builder.visual_quality import inspect_visual_quality


def _brief():
    return {'design_decision': {'primary_style': {'style_id': 'TEST'}}, 'slide_plan': []}


def test_selector_records_auditable_reason_and_similarity():
    slides=[
        {'slide_number':1,'title':'Khái niệm du lịch bền vững','intent':'explanation','content_type':'explanation','text':'Khái niệm và nguyên tắc.'},
        {'slide_number':2,'title':'Khái niệm du lịch có trách nhiệm','intent':'explanation','content_type':'explanation','text':'Khái niệm và nguyên tắc.'},
    ]
    result=LayoutSelectionEngine(DEFAULT_REGISTRY).select(_brief(),slides)
    assert all(x['selection_reason'] and 'content-fit=' in x['selection_reason'] for x in result['slide_layout_map'])
    assert result['slide_layout_map'][1]['similarity_to_recent_slides'] > 0
    assert 'layout_counts' in result['repetition_audit']


def test_intelligent_layout_engine_uses_multiple_families_and_explains_repeats():
    slides=[
      {'slide_number':1,'title':'Mở đầu','content_type':'opening','intent':'opening','visual_family':'full_bleed_photography'},
      {'slide_number':2,'title':'Một khái niệm','content_type':'definition','intent':'definition','visual_family':'split_screen'},
      {'slide_number':3,'title':'Nhóm ý chính','content_type':'classification','intent':'classification','visual_family':'infographic'},
      {'slide_number':4,'title':'Mốc thời gian','content_type':'chronology','intent':'chronology','visual_family':'timeline'},
      {'slide_number':5,'title':'Số liệu','content_type':'statistics','intent':'statistics','visual_family':'data_visualization'},
      {'slide_number':6,'title':'So sánh','content_type':'comparison','intent':'comparison','visual_family':'comparison'},
      {'slide_number':7,'title':'Các bước','content_type':'steps','intent':'steps','visual_family':'process_diagram'},
      {'slide_number':8,'title':'Thông điệp','content_type':'key_message','intent':'key_message','visual_family':'editorial'},
      {'slide_number':9,'title':'Ảnh dẫn chuyện','content_type':'visual_story','intent':'visual_story','visual_family':'asymmetric_composition'},
      {'slide_number':10,'title':'Kết luận','content_type':'conclusion','intent':'conclusion','visual_family':'closing_statement'},
    ]
    result=IntelligentLayoutEngine().choose({},slides)
    assert result['layout_diversity'] >= 8
    assert all(s['selection_reason'] for s in result['slides'])
    assert {'L-01','L-02','L-03','L-04','L-06','L-07','L-08','L-11','L-12'} <= {s['layout_id'] for s in result['slides']}


def test_density_review_flags_sparse_and_dense_slides(tmp_path):
    p=tmp_path/'density.pptx'; prs=Presentation(); prs.slide_width=Inches(13.333); prs.slide_height=Inches(7.5)
    sparse=prs.slides.add_slide(prs.slide_layouts[6]); sh=sparse.shapes.add_textbox(Inches(1),Inches(1),Inches(5),Inches(.8)); sh.text='Short'; sh.text_frame.paragraphs[0].font.size=Pt(30)
    dense=prs.slides.add_slide(prs.slide_layouts[6])
    for i in range(24):
        box=dense.shapes.add_textbox(Inches(.4+(i%4)*3), Inches(.3+(i//4)*1.05), Inches(2.7), Inches(.7))
        box.text=('Dense content block with enough words to create a visually crowded composition. ' * 2)
        box.text_frame.paragraphs[0].font.size=Pt(11)
    prs.save(p)
    result=inspect_visual_quality(p)
    assert result['slide_visual_reviews'][0]['components']['content_density'] < 100
    assert result['slide_visual_reviews'][1]['components']['content_density'] < 100


def test_hierarchy_review_explains_title_body_ratio(tmp_path):
    p=tmp_path/'hierarchy.pptx'; prs=Presentation(); prs.slide_width=Inches(13.333); prs.slide_height=Inches(7.5)
    s=prs.slides.add_slide(prs.slide_layouts[6])
    title=s.shapes.add_textbox(Inches(1),Inches(.5),Inches(10),Inches(1)); title.name='!!deck-title'; title.text='A clear headline'; title.text_frame.paragraphs[0].font.size=Pt(32)
    body=s.shapes.add_textbox(Inches(1),Inches(2),Inches(8),Inches(2)); body.text='Supporting explanation'; body.text_frame.paragraphs[0].font.size=Pt(16)
    prs.save(p); result=inspect_visual_quality(p)
    review=result['slide_visual_reviews'][0]
    assert review['components']['visual_hierarchy']==100
    assert any('ratio' in x for x in review['evidence']['visual_hierarchy'])


def test_layout_audit_tracks_family_distribution_and_repeats(tmp_path):
    p=tmp_path/'deck.pptx'; prs=Presentation(); prs.slides.add_slide(prs.slide_layouts[6]); prs.slides.add_slide(prs.slide_layouts[6]); prs.save(p)
    audit=tmp_path/'layout.json'; audit.write_text(json.dumps({'slides':[{'slide_number':1,'layout_id':'L-02','selection_reason':'Editorial split.'},{'slide_number':2,'layout_id':'L-02','selection_reason':'Definition split.'}]}),encoding='utf-8')
    result=inspect_visual_quality(p,audit)
    assert result['layout_analysis']['layout_counts']=={'L-02':2}
    assert result['layout_analysis']['consecutive_repeats']==1


def test_asset_selector_normalizes_vietnamese_and_returns_provenance(tmp_path):
    Image.frombytes('RGB',(1200,900),bytes(v for y in range(900) for x in range(1200) for v in (((x//8)%2)*220+20,80,90))).save(tmp_path/'vietnam_cuisine.jpg')
    selected=VisualAssetSelector().select('Ẩm thực địa phương',tmp_path)
    assert selected and selected['provenance']=='user_supplied_asset_directory'
    assert selected['semantic_matches'] > 0


def test_asset_selector_returns_none_without_semantic_match(tmp_path):
    Image.new('RGB',(1200,900),(20,80,90)).save(tmp_path/'generic_texture.jpg')
    assert VisualAssetSelector().select('timeline process chart',tmp_path) is None


def test_visual_review_detects_low_contrast_text(tmp_path):
    from pptx.dml.color import RGBColor
    p=tmp_path/'contrast.pptx'; prs=Presentation(); prs.slide_width=Inches(13.333); prs.slide_height=Inches(7.5)
    s=prs.slides.add_slide(prs.slide_layouts[6]); s.background.fill.solid(); s.background.fill.fore_color.rgb=RGBColor(245,245,245)
    box=s.shapes.add_textbox(Inches(1),Inches(1),Inches(8),Inches(1)); box.name='!!deck-title'; box.text='Low contrast headline'
    run=box.text_frame.paragraphs[0].runs[0]; run.font.size=Pt(30); run.font.color.rgb=RGBColor(230,230,230)
    prs.save(p); result=inspect_visual_quality(p)
    assert result['slide_visual_reviews'][0]['components']['contrast'] < 100
    assert result['slide_visual_reviews'][0]['evidence']['contrast'][1]


def test_asset_selector_rejects_blurry_semantic_photo(tmp_path):
    Image.new('RGB',(1200,900),(128,128,128)).save(tmp_path/'cultural_gathering.png')
    assert VisualAssetSelector().select('văn hóa cộng đồng',tmp_path) is None


def test_renderer_keeps_multiple_native_charts_editable(tmp_path):
    from slideforge.pptx_builder.renderer import render_plan
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    p=tmp_path/'two-charts.pptx'
    plan={'plan_type':'SLIDEFORGE Unified Design Plan','project_metadata':{'topic':'Test'},
          'design_brief':{'design_decision':{'primary_style':{'style_id':'SF-05'}}},'visual_theme':'nature_cinematic',
          'slide_structure':[{'title':'Two native charts','text':'Data story','chart':{'type':'column','categories':['A','B'],'values':[2,3]},
                              'secondary_chart':{'type':'bar','categories':['C','D'],'values':[4,5]},
                              'chart_heading':'PRIMARY','secondary_chart_heading':'SECONDARY'}],
          'layout_map':{'slide_layout_map':[{'slide_number':1,'layout_id':'L-06'}]},'motion_map':{'slides':[]}}
    render_plan(plan,p); prs=Presentation(str(p))
    charts=[sh for sl in prs.slides for sh in sl.shapes if sh.shape_type==MSO_SHAPE_TYPE.CHART]
    assert len(charts)==2
