from pathlib import Path
import csv
import pytest
from pptx import Presentation
from docx import Document
from slideforge.content_intelligence import SourceExtractor, ContentIntelligence, StorylinePlanner, SlideComposer


def test_extract_markdown_with_stable_block_ids(tmp_path):
    p=tmp_path/'source.md'; p.write_text('# Title\n\nA paragraph with evidence.',encoding='utf-8')
    doc=SourceExtractor().extract(p)
    assert doc['block_count']==2
    assert doc['blocks'][1]['id']=='source:B002'
    assert doc['blocks'][1]['source_file']=='source.md'


def test_extract_csv_preserves_units_and_source_fields(tmp_path):
    p=tmp_path/'data.csv'; p.write_text('year,value,unit,source\n2024,17.6,million,Authority',encoding='utf-8')
    doc=SourceExtractor().extract(p)
    assert '17.6' in doc['text'] and 'million' in doc['text'] and 'Authority' in doc['text']


def test_extract_json_is_deterministic(tmp_path):
    p=tmp_path/'data.json'; p.write_text('{"value":17.6,"unit":"million"}',encoding='utf-8')
    assert '17.6' in SourceExtractor().extract(p)['text']


def test_extract_docx_text(tmp_path):
    p=tmp_path/'a.docx'; doc=Document(); doc.add_paragraph('Document source'); doc.save(p)
    assert 'Document source' in SourceExtractor().extract(p)['text']


def test_extract_pptx_text(tmp_path):
    p=tmp_path/'a.pptx'; prs=Presentation(); sl=prs.slides.add_slide(prs.slide_layouts[6]); sl.shapes.add_textbox(0,0,100,100).text='Slide source'; prs.save(p)
    assert 'Slide source' in SourceExtractor().extract(p)['text']


def test_unsupported_format_fails_closed(tmp_path):
    p=tmp_path/'a.pdf'; p.write_text('not parsed')
    with pytest.raises(ValueError): SourceExtractor().extract(p)


def test_missing_file_fails(tmp_path):
    with pytest.raises(FileNotFoundError): SourceExtractor().extract(tmp_path/'missing.md')


def test_exact_duplicate_blocks_are_flagged(tmp_path):
    p=tmp_path/'a.md'; p.write_text('A unique sentence.\n\nA unique sentence.')
    ext=SourceExtractor().extract_many([p]); inv=ContentIntelligence().analyze(ext)
    assert inv['duplicates']==[{'block_id':'a:B002','duplicate_of':'a:B001'}]


def test_numeric_evidence_retains_source_reference(tmp_path):
    p=tmp_path/'a.md'; p.write_text('International visitors reached 17.6 million in 2024.')
    inv=ContentIntelligence().analyze(SourceExtractor().extract_many([p]))
    assert inv['facts'][0]['block_id']=='a:B001'
    assert any(v.startswith('17.6') for v in inv['facts'][0]['numeric_values'])


def test_explicit_missing_data_placeholder_is_flagged(tmp_path):
    p=tmp_path/'a.md'; p.write_text('Visitor number: TBD')
    inv=ContentIntelligence().analyze(SourceExtractor().extract_many([p]))
    assert inv['missing_data'][0]['reason']=='explicit_placeholder_or_unknown'


def test_conflicting_values_are_reported(tmp_path):
    p=tmp_path/'a.md'; p.write_text('Tourism arrivals were 12.6 million in 2023.\n\nTourism arrivals were 17.6 million in 2023.')
    inv=ContentIntelligence().analyze(SourceExtractor().extract_many([p]))
    assert len(inv['conflicts'])==1


def test_inventory_provenance_is_complete(tmp_path):
    p=tmp_path/'a.md'; p.write_text('A source paragraph.')
    inv=ContentIntelligence().analyze(SourceExtractor().extract_many([p]))
    assert inv['provenance_complete'] is True
    assert inv['no_synthetic_facts'] is True


def test_storyline_uses_information_groups_not_paragraph_count(tmp_path):
    p=tmp_path/'a.md'; p.write_text('Concept: tourism matters.\n\nConcept: tourism matters.\n\nConcept: local culture matters.')
    inv=ContentIntelligence().analyze(SourceExtractor().extract_many([p]))
    plan=StorylinePlanner().plan(inv,title='Topic')
    assert plan['slide_count'] < inv['block_count']


def test_storyline_explicit_beats_require_source_ids(tmp_path):
    p=tmp_path/'a.md'; p.write_text('A concept is supported.')
    inv=ContentIntelligence().analyze(SourceExtractor().extract_many([p]))
    with pytest.raises(ValueError): StorylinePlanner().plan(inv,story_beats=[{'key_message':'Unsupported','source_block_ids':['fake:B001']}])


def test_composer_disallows_charts_without_numeric_source(tmp_path):
    p=tmp_path/'a.md'; p.write_text('Responsible tourism respects local communities.')
    inv=ContentIntelligence().analyze(SourceExtractor().extract_many([p]))
    story={'slides':[{'slide_id':'S01','role':'evidence','intent':'data','key_message':'No data','source_block_ids':['a:B001']}]}
    comp=SlideComposer().compose(story,inv)
    assert comp['slides'][0]['chart_allowed'] is False


def test_composer_allows_chart_with_source_numeric_evidence(tmp_path):
    p=tmp_path/'a.md'; p.write_text('Visitor arrivals reached 17.6 million in 2024.')
    inv=ContentIntelligence().analyze(SourceExtractor().extract_many([p]))
    story={'slides':[{'slide_id':'S01','role':'evidence','intent':'data','key_message':'17.6 million','source_block_ids':['a:B001']}]}
    comp=SlideComposer().compose(story,inv)
    assert comp['slides'][0]['chart_allowed'] is True


def test_composer_keeps_legacy_layout_registry_ids():
    assert set(SlideComposer.LAYOUTS.values()).issubset({'L-02','L-04','L-05','L-06','L-07','L-08','L-11','L-13','L-14'})


def test_storyline_source_mapping_is_complete(tmp_path):
    p=tmp_path/'a.md'; p.write_text('Tourism is important.\n\nVisitors reached 17.6 million in 2024.')
    inv=ContentIntelligence().analyze(SourceExtractor().extract_many([p]))
    plan=StorylinePlanner().plan(inv)
    assert plan['source_block_ids_used']
    assert plan['no_unsupported_claims'] is True


def test_data_integrity_preserves_unit_and_provenance(tmp_path):
    from slideforge.content_intelligence import DataIntegrity
    p=tmp_path/'data.csv'; p.write_text('dataset,category,value,unit,year,source,source_date\narrivals,2024,17.6,million,2024,synthetic demo,na\n')
    d=DataIntegrity().load_csv(p)['datasets']['arrivals']
    assert d['unit']=='million' and d['sources']==['synthetic demo'] and d['synthetic'] is True


def test_data_integrity_rejects_mixed_units(tmp_path):
    from slideforge.content_intelligence import DataIntegrity
    p=tmp_path/'data.csv'; p.write_text('dataset,category,value,unit,year,source,source_date\nx,a,10,percent,2024,source,na\nx,b,20,million,2024,source,na\n')
    with pytest.raises(ValueError): DataIntegrity().load_csv(p)


def test_data_integrity_rejects_missing_source(tmp_path):
    from slideforge.content_intelligence import DataIntegrity
    p=tmp_path/'data.csv'; p.write_text('dataset,category,value,unit,year,source,source_date\nx,a,10,percent,2024,,na\n')
    with pytest.raises(ValueError): DataIntegrity().load_csv(p)


def test_data_integrity_chart_values_must_match_source(tmp_path):
    from slideforge.content_intelligence import DataIntegrity
    p=tmp_path/'data.csv'; p.write_text('dataset,category,value,unit,year,source,source_date\nx,a,10,percent,2024,source,na\nx,b,20,percent,2024,source,na\n')
    d=DataIntegrity().load_csv(p)['datasets']['x']
    assert DataIntegrity().validate_chart({'categories':['a','b'],'values':[10,21]},d)['valid'] is False


def test_data_integrity_accepts_exact_chart_payload(tmp_path):
    from slideforge.content_intelligence import DataIntegrity
    p=tmp_path/'data.csv'; p.write_text('dataset,category,value,unit,year,source,source_date\nx,a,10,percent,2024,source,na\nx,b,20,percent,2024,source,na\n')
    d=DataIntegrity().load_csv(p)['datasets']['x']
    assert DataIntegrity().validate_chart({'categories':['a','b'],'values':[10,20]},d)['valid'] is True


def test_extract_xlsx_resolves_shared_strings(tmp_path):
    from openpyxl import Workbook
    p=tmp_path/'data.xlsx'; wb=Workbook(); ws=wb.active; ws.append(['Year','Value','Unit']); ws.append([2024,17.6,'million']); wb.save(p)
    text=SourceExtractor().extract(p)['text']
    assert 'Year' in text and 'Value' in text and 'million' in text and '17.6' in text


def test_extract_pdf_text_layer(tmp_path):
    from reportlab.pdfgen import canvas
    p=tmp_path/'source.pdf'; c=canvas.Canvas(str(p)); c.drawString(72,720,'PDF source evidence'); c.save()
    doc=SourceExtractor().extract(p)
    assert 'PDF source evidence' in doc['text'] and doc['extraction_method']=='pdf_text'
