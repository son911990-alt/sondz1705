"""Synthetic real-world ingestion fixtures; no personal or production data."""
import csv
import json
import shutil
import zipfile
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont
from docx import Document
from openpyxl import Workbook
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.util import Inches
from reportlab.pdfgen import canvas

from slideforge.content_intelligence import SourceExtractor, ContentIntelligence, DataIntegrity


def test_docx_preserves_heading_paragraph_list_and_table_order(tmp_path):
    p=tmp_path/'chapters.docx'; d=Document(); d.add_heading('Chapter One',1); d.add_paragraph('Opening paragraph.'); d.add_paragraph('First action',style='List Bullet'); t=d.add_table(rows=2,cols=2); t.cell(0,0).text='Metric'; t.cell(0,1).text='Value'; t.cell(1,0).text='Visitors'; t.cell(1,1).text='120'; d.add_heading('Chapter Two',1); d.add_paragraph('Closing paragraph.'); d.save(p)
    r=SourceExtractor().extract(p)
    kinds=[x['kind'] for x in r['blocks']]
    assert kinds[0]=='heading' and kinds[1]=='paragraph' and kinds[2]=='list_item'
    assert 'table_header' in kinds and 'Chapter Two' in r['text']
    assert r['blocks'][-1]['locator'].startswith('paragraph:')


def test_pptx_extracts_text_table_image_and_native_chart(tmp_path):
    p=tmp_path/'deck.pptx'; prs=Presentation(); s=prs.slides.add_slide(prs.slide_layouts[6]); s.shapes.add_textbox(Inches(1),Inches(1),Inches(4),Inches(1)).text='Slide headline'
    tb=s.shapes.add_table(2,2, Inches(1), Inches(2), Inches(4), Inches(1)).table; tb.cell(0,0).text='Region'; tb.cell(0,1).text='Count'; tb.cell(1,0).text='North'; tb.cell(1,1).text='8'
    data=CategoryChartData(); data.categories=['North','South']; data.add_series('Count',[8,9]); s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(1), Inches(3.2), Inches(4), Inches(2), data)
    img=tmp_path/'photo.png'; Image.new('RGB',(100,80),'white').save(img); s.shapes.add_picture(str(img), Inches(6), Inches(1), width=Inches(2)); prs.save(p)
    r=SourceExtractor().extract(p)
    assert {'paragraph','table_header','chart_metadata','chart_series','image_metadata'} <= {b['kind'] for b in r['blocks']}
    assert r['stats']['slides']==1 and r['stats']['charts']==1 and r['stats']['images']==1
    assert 'North: 8' in r['text']


def test_xlsx_preserves_sheet_order_formulas_and_cached_values(tmp_path):
    p=tmp_path/'multi.xlsx'; w=Workbook(); a=w.active; a.title='Summary'; a.append(['Metric','Value']); a.append(['Total',12]); b=w.create_sheet('Calculations'); b.append(['Formula']); b.append(['=6*2']); w.save(p)
    r=SourceExtractor().extract(p)
    assert 'Sheet: Summary' in r['text'] and 'Sheet: Calculations' in r['text']
    assert '=6*2' in r['text'] and r['stats']['sheets']==2
    assert 'cached=' in r['text']


def test_csv_missing_cells_are_preserved_and_reported(tmp_path):
    p=tmp_path/'gaps.csv'; p.write_text('name,value,unit\nA,10,people\nB,,people\nC,12\n',encoding='utf-8')
    r=SourceExtractor().extract(p)
    assert r['status']=='partial' and 'missing/blank cells' in ' '.join(r['warnings'])
    assert 'value: ' in r['text']


def test_pdf_text_pages_keep_page_locators(tmp_path):
    p=tmp_path/'pages.pdf'; c=canvas.Canvas(str(p)); c.drawString(72,720,'First page evidence'); c.showPage(); c.drawString(72,720,'Second page evidence'); c.save()
    r=SourceExtractor().extract(p)
    assert 'First page evidence' in r['text'] and 'Second page evidence' in r['text']
    assert any(b['locator'].startswith('page:2') for b in r['blocks'])


def test_scan_pdf_ocr_or_explicit_unavailable_warning(tmp_path):
    p=tmp_path/'scan.pdf'; image=tmp_path/'scan.png'; im=Image.new('RGB',(1600,900),'white'); draw=ImageDraw.Draw(im); draw.text((100,300),'SYNTHETIC SCAN REPORT 2026',fill='black'); im.save(image)
    c=canvas.Canvas(str(p)); c.drawImage(str(image),0,0,width=595,height=842); c.save()
    r=SourceExtractor().extract(p)
    if shutil.which('tesseract'):
        assert 'OCR' in r['extraction_method'] or any('OCR' in w for w in r['warnings']) or any('ocr' in b['kind'] for b in r['blocks'])
    else:
        assert 'OCR unavailable' in ' '.join(r['warnings'])
    assert r['stats']['pages_without_text']==[1]


def test_image_ocr_reports_metadata_and_text_or_limit(tmp_path):
    p=tmp_path/'sign.png'; im=Image.new('RGB',(1200,400),'white'); ImageDraw.Draw(im).text((50,100),'SYNTHETIC IMAGE TEXT 2026',fill='black'); im.save(p)
    r=SourceExtractor().extract(p)
    assert r['stats']['image_width']==1200
    assert r['status'] in {'success','partial'}
    assert 'tesseract' in r['extraction_method'] or 'OCR unavailable' in ' '.join(r['warnings'])


def test_corrupt_and_unsupported_files_are_isolated_in_batch(tmp_path):
    bad=tmp_path/'broken.docx'; bad.write_bytes(b'not a zip archive'); unknown=tmp_path/'unknown.xyz'; unknown.write_text('x'); good=tmp_path/'good.md'; good.write_text('Recovered content.')
    batch=SourceExtractor().extract_many([bad,unknown,good])
    assert batch['status']=='partial' and len(batch['failures'])==2
    assert batch['documents'][0]['source_file']=='good.md'


def test_ooxml_zip_bomb_limits_fail_closed(tmp_path, monkeypatch):
    p=tmp_path/'oversized.docx'; p.write_bytes(b'not relevant')
    ex=SourceExtractor(); monkeypatch.setattr(ex,'_check_zip',lambda path: (_ for _ in ()).throw(ValueError('OOXML expanded-size limit exceeded.')))
    with pytest.raises(ValueError,match='expanded-size'): ex.extract(p)


def test_source_ids_are_stable_and_locator_specific(tmp_path):
    p=tmp_path/'stable.md'; p.write_text('# Heading\n\nEvidence 12 units.')
    a=SourceExtractor().extract(p); b=SourceExtractor().extract(p)
    assert [x['source_id'] for x in a['blocks']]==[x['source_id'] for x in b['blocks']]
    assert a['blocks'][0]['source_id'] != a['blocks'][1]['source_id']


def test_content_inventory_keeps_trace_and_illustrative_classification(tmp_path):
    p=tmp_path/'evidence.md'; p.write_text('Official result: 12 million visitors in 2024.\n\nIllustrative example: 15 million visitors in 2025.')
    inventory=ContentIntelligence().analyze(SourceExtractor().extract_many([p]))
    assert inventory['provenance_complete']
    assert {f['evidence_class'] for f in inventory['facts']}=={'source_fact','illustrative'}
    assert all(x['source_id'] and x['locator'] for x in inventory['source_traceability'].values())


def test_csv_data_integrity_flags_missing_and_mixed_units(tmp_path):
    p=tmp_path/'mixed.csv'; p.write_text('dataset,category,value,unit,year,source,source_date\nx,A,10,people,2024,source,2024-01-01\nx,B,,people,2024,source,2024-01-01\nx,C,12,kg,2024,source,2024-01-01')
    r=DataIntegrity().load_csv(p, strict=False)
    assert r['invalid_row_count']==2
    assert {'mixed_units','non_numeric_value'} <= {x['type'] for x in r['issues']}


def test_chart_recommendation_requires_paired_numeric_values():
    assert DataIntegrity.recommend_chart({'categories':['A'],'values':[1]})['allowed'] is False
    assert DataIntegrity.recommend_chart({'categories':['A','B'],'values':[1,2],'unit':'people','sources':['official']})['allowed'] is True


def test_duplicate_and_conflicting_multi_source_files_are_detected(tmp_path):
    a=tmp_path/'a.md'; b=tmp_path/'b.md'; a.write_text('Arrivals were 12 million in 2024.\n\nCommon definition text.'); b.write_text('Common definition text.\n\nArrivals were 17 million in 2024.')
    inventory=ContentIntelligence().analyze(SourceExtractor().extract_many([a,b]))
    assert inventory['duplicates'] and inventory['conflicts']


def test_json_and_markdown_and_text_multi_source_batch(tmp_path):
    j=tmp_path/'data.json'; j.write_text(json.dumps({'value':7,'unit':'count'})); m=tmp_path/'notes.md'; m.write_text('# Note\n\nContext.'); t=tmp_path/'readme.txt'; t.write_text('Plain text.')
    batch=SourceExtractor().extract_many([j,m,t])
    assert batch['status']=='success' and batch['report']['succeeded_files']==3


def test_xlsx_table_metadata_is_extracted(tmp_path):
    from openpyxl.worksheet.table import Table, TableStyleInfo
    p=tmp_path/'table.xlsx'; w=Workbook(); ws=w.active; ws.title='Data'; ws.append(['Name','Value']); ws.append(['A',3]); tab=Table(displayName='MetricsTable',ref='A1:B2'); tab.tableStyleInfo=TableStyleInfo(name='TableStyleMedium2',showRowStripes=True); ws.add_table(tab); w.save(p)
    r=SourceExtractor().extract(p)
    assert 'MetricsTable' in r['text'] and any(x['kind']=='table_metadata' for x in r['blocks'])


def test_large_csv_processing_is_bounded_and_repeatable(tmp_path):
    p=tmp_path/'large.csv'
    with p.open('w',encoding='utf-8',newline='') as f:
        w=csv.writer(f); w.writerow(['id','value','unit']); w.writerows((i,i*2,'count') for i in range(10000))
    ex=SourceExtractor(); a=ex.extract(p); b=ex.extract(p)
    assert a['block_count']==10001 and a['text']==b['text']
    assert a['stats']['bytes']<2_000_000 and a['stats']['elapsed_seconds']<30


def test_unit_inconsistencies_are_not_silently_reconciled(tmp_path):
    p=tmp_path/'units.md'; p.write_text('Visitors reached 12 million in 2024.\n\nVisitors reached 12 thousand in 2024.')
    inventory=ContentIntelligence().analyze(SourceExtractor().extract_many([p]))
    assert inventory['unit_inconsistencies']


def test_ingestion_facade_returns_three_audit_reports(tmp_path):
    from slideforge.content_intelligence import SourceIngestionPipeline
    p=tmp_path/'multi.md'; p.write_text('Source statement: 14 visits in 2024.')
    result=SourceIngestionPipeline().run([p])
    assert result['document_ingestion_report']['files']['succeeded_files']==1
    assert result['source_traceability_report']['provenance_complete']
    assert result['data_integrity_report']['content_facts'][0]['source_id']


def test_xlsx_data_integrity_reads_validated_dataset(tmp_path):
    p=tmp_path/'valid.xlsx'; w=Workbook(); ws=w.active; ws.title='Data'; ws.append(['dataset','category','value','unit','year','source','source_date']); ws.append(['x','A',10,'people',2024,'synthetic','2024-01-01']); ws.append(['x','B',20,'people',2024,'synthetic','2024-01-01']); w.save(p)
    r=DataIntegrity().load_xlsx(p,'Data')
    assert r['valid_row_count']==2 and r['datasets']['x']['values']==[10.0,20.0]
    assert r['chart_recommendations']['x']['allowed'] is True


def test_distinct_yearly_dataset_rows_are_not_reported_as_conflicts(tmp_path):
    p=tmp_path/'years.csv'; p.write_text('year,value\n2023,120\n2024,145\n2025,160')
    inventory=ContentIntelligence().analyze(SourceExtractor().extract_many([p]))
    assert inventory['conflicts']==[]
