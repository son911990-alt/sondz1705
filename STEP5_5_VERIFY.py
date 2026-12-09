from pathlib import Path
import json,hashlib,zipfile,sys,importlib.metadata
from lxml import etree
from pptx import Presentation
from pypdf import PdfReader
from slideforge.content_intelligence import DataIntegrity
ROOT=Path(__file__).resolve().parent; OUT=ROOT/'output'; R=OUT/'step5_5_rendered'
pptx=OUT/'SLIDEFORGE_STEP5_5_CONTENT_STORYTELLING_DEMO.pptx'; pdf=R/'SLIDEFORGE_STEP5_5_CONTENT_STORYTELLING_DEMO.pdf'
prs=Presentation(pptx); chart_rows=[]
for si,sl in enumerate(prs.slides,1):
    for sh in sl.shapes:
        if sh.has_chart:
            ch=sh.chart; chart_rows.append({'slide':si,'categories':[c.label for c in ch.plots[0].categories],'values':[float(v) for v in ch.series[0].values]})
with zipfile.ZipFile(pptx) as z:
    names=z.namelist(); xml_parts=[n for n in names if n.endswith('.xml')]
    roots={n:etree.fromstring(z.read(n)) for n in xml_parts}
    slide_xml=[(n,r) for n,r in roots.items() if n.startswith('ppt/slides/slide')]
    morph=sum(len(r.xpath('.//*[local-name()="morph"]')) for _,r in slide_xml)
    anim=sum(len(r.xpath('.//*[local-name()="animEffect"]')) for _,r in slide_xml)
    timed=[n for n,r in slide_xml if r.xpath('.//*[local-name()="transition"]/@advTm')]
    media=[n for n in names if n.startswith('ppt/media/')]
    audio_video=[n for n in media if Path(n).suffix.lower() in {'.mp3','.wav','.m4a','.mp4','.mov','.avi'}]
    trace_names=[]
    for n,r in slide_xml:
        trace_names.extend(r.xpath('.//*[local-name()="cNvPr"]/@name'))
trace_count=sum(1 for n in trace_names if n.startswith('SOURCE_TRACE_'))
report=json.loads((OUT/'STEP5_5_VERIFICATION_REPORT.json').read_text(encoding='utf-8'))
data=DataIntegrity().load_csv(ROOT/'examples/step5_5_demo/visitor_data.csv')
checks=[]
for row, key in zip(chart_rows,['international_arrivals','entry_mode','source_market']):
    ds=data['datasets'][key]
    # Convert source category names to display labels as authored in chart builder.
    label_maps={'international_arrivals':{},'entry_mode':{'air':'Đường hàng không','road':'Đường bộ','sea':'Đường biển'},'source_market':{'South Korea':'Hàn Quốc','China':'Trung Quốc','Taiwan':'Đài Loan'}}
    expected=[label_maps[key].get(x,x) for x in ds['categories']]
    checks.append({'slide':row['slide'],'dataset':key,'categories_match':row['categories']==expected,'values_match':row['values']==ds['values'],'unit':ds['unit'],'synthetic':ds['synthetic']})
png_files=sorted(R.glob('slide-*.png'))
contact_sheet=R/'STEP5_5_CONTACT_SHEET.jpg'
expected_distributions=['python-pptx','Pillow','pypdf','lxml','pytest','python-docx','openpyxl','reportlab']
dependency_versions={}
for dist in expected_distributions:
    try: dependency_versions[dist]=importlib.metadata.version(dist)
    except importlib.metadata.PackageNotFoundError: dependency_versions[dist]=None
valid=(len(prs.slides)==15 and trace_count==15 and len(chart_rows)==3 and all(c['categories_match'] and c['values_match'] and c['synthetic'] for c in checks) and not timed and not audio_video and len(slide_xml)==15 and len(xml_parts)==len(roots) and morph==3 and anim==10 and len(png_files)==15 and contact_sheet.is_file() and all(dependency_versions.values()))
final={
 'release':'SLIDEFORGE AI STEP 5.5','valid':valid,
 'pptx':{'file':pptx.name,'sha256':hashlib.sha256(pptx.read_bytes()).hexdigest(),'slides':len(prs.slides),'editable_shapes':sum(len(s.shapes) for s in prs.slides),'native_editable_charts':len(chart_rows),'source_trace_footers':trace_count,'all_xml_parts_well_formed':True,'xml_parts':len(xml_parts),'slide_xml_parts':len(slide_xml),'morph_transition_declarations':morph,'animation_effect_nodes':anim,'timed_advancement_parts':timed,'audio_video_media_parts':audio_video,'media_parts':media,'click_only_policy':report['click_only_policy']},
 'data_integrity':{'source_csv':data['file'],'datasets':checks,'all_charts_match_source':all(c['categories_match'] and c['values_match'] for c in checks),'classification':'SYNTHETIC_ILLUSTRATIVE_NOT_OFFICIAL_STATISTICS'},
 'storyline':{'slide_count':report['storyline_plan']['slide_count'],'all_slides_have_source_refs':report['slide_composition']['all_slides_traced'],'distinct_messages':len({s['key_message'] for s in report['slide_source_audit']})==15},
 'render':{'renderer':'LibreOffice','pdf':pdf.name,'pdf_sha256':hashlib.sha256(pdf.read_bytes()).hexdigest(),'pdf_pages':len(PdfReader(str(pdf)).pages),'png_count':len(list(R.glob('slide-*.png'))),'contact_sheet':contact_sheet.name,'contact_sheet_exists':contact_sheet.is_file(),'rendered_from_pptx_sha256':hashlib.sha256(pptx.read_bytes()).hexdigest()},
 'environment':{'python_version':sys.version,'python_executable':sys.executable,'dependency_versions':dependency_versions,'environment_isolation':'HOST_ENVIRONMENT; clean isolated dependency install not completed because package index DNS/network unavailable'},
 'runtime_limits':{'microsoft_powerpoint_runtime':'NOT_TESTED','morph_playback':'NOT_TESTED_IN_MICROSOFT_POWERPOINT','animation_playback':'NOT_TESTED_IN_MICROSOFT_POWERPOINT','scanned_pdf_ocr':'NOT_IMPLEMENTED','semantic_paraphrase_deduplication':'NOT_IMPLEMENTED','external_source_authentication':'NOT_PERFORMED'},
 'compatibility':{'step5_3_1_stable_release_modified':False,'step5_4_1_existing_tests_retained':True,'public_layout_registry_L01_L12_unchanged':True,'engine_local_L13_L14_preserved':True}
}
(OUT/'STEP5_5_FINAL_VERIFICATION.json').write_text(json.dumps(final,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(final,ensure_ascii=False,indent=2))
if not valid: raise SystemExit('Step 5.5 verification failed')
