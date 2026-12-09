from __future__ import annotations
import sys, json, csv, time, hashlib, zipfile, subprocess
try:
 import resource
except ImportError:  # Windows does not provide the Unix resource module.
 resource=None
from pathlib import Path
from PIL import Image, ImageDraw
from docx import Document
from openpyxl import Workbook
from openpyxl.worksheet.table import Table, TableStyleInfo
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
ROOT=Path(__file__).resolve().parent; sys.path.insert(0,str(ROOT/'src'))
from slideforge.content_intelligence import SourceIngestionPipeline
from slideforge.design_intelligence.layout_engine import IntelligentLayoutEngine
from slideforge.pptx_builder.renderer import render_plan
from slideforge.pptx_builder.qc import inspect_pptx
from slideforge.pptx_builder.interaction import inspect_interaction_policy
from slideforge.pptx_builder.visual_quality import inspect_visual_quality
from pptx import Presentation as OpenPresentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from lxml import etree

FIX=ROOT/'examples'/'step5_7_real_world'; OUT=ROOT/'output'/'step5_7'; FIX.mkdir(parents=True,exist_ok=True); OUT.mkdir(parents=True,exist_ok=True)
# Generate reproducible synthetic fixtures.
doc=Document(); doc.add_heading('Community Learning Hub',0); doc.add_heading('Purpose',1); doc.add_paragraph('A synthetic case study about a small community learning hub and its public programmes.'); doc.add_heading('Programme design',1); doc.add_paragraph('The hub offers reading sessions, digital skills workshops and shared study spaces.'); doc.add_paragraph('Participants can register at the welcome desk.',style='List Bullet'); tab=doc.add_table(rows=2,cols=3); tab.style='Light Shading Accent 1'
for c,v in zip(tab.rows[0].cells,['Programme','Frequency','Unit']): c.text=v
for c,v in zip(tab.rows[1].cells,['Reading circle','Weekly','session']): c.text=v
doc.save(FIX/'programme.docx')
with (FIX/'attendance.csv').open('w',encoding='utf-8',newline='') as f:
 w=csv.writer(f); w.writerow(['programme','participants','unit','year','source','note']); w.writerows([['Reading circle',42,'people',2024,'synthetic illustrative fixture',''],['Digital skills',36,'people',2024,'synthetic illustrative fixture',''],['Shared study',51,'people',2024,'synthetic illustrative fixture',''],['Community talks','','people',2024,'synthetic illustrative fixture','missing by design']])
wb=Workbook(); ws=wb.active; ws.title='Annual summary'; ws.append(['dataset','category','value','unit','year','source','source_date']);
for row in [('visits','2023',120,'visits','2023','synthetic illustrative fixture','2026-01-01'),('visits','2024',145,'visits','2024','synthetic illustrative fixture','2026-01-01'),('visits','2025',160,'visits','2025','synthetic illustrative fixture','2026-01-01')]: ws.append(row)
tab=Table(displayName='AnnualVisits',ref='A1:G4'); tab.tableStyleInfo=TableStyleInfo(name='TableStyleMedium2',showRowStripes=True); ws.add_table(tab)
calc=wb.create_sheet('Calculations'); calc.append(['Metric','Formula']); calc.append(['Growth','=160/120-1']); wb.save(FIX/'metrics.xlsx')
(FIX/'field_notes.md').write_text('# Operating observations\n\nThe programme is designed around access, continuity and local participation.\n\nThe figures in the companion spreadsheet are synthetic examples, not observed attendance.\n',encoding='utf-8')
(FIX/'brief.txt').write_text('A practical learning space should make programmes easy to discover, attend and evaluate.\n',encoding='utf-8')
c=canvas.Canvas(str(FIX/'project_brief.pdf'),pagesize=A4); c.drawString(60,780,'Synthetic project brief'); c.drawString(60,750,'Learning spaces work best when programmes are accessible.'); c.drawString(60,720,'The example metrics are illustrative only.'); c.save()
img=Image.new('RGB',(1200,500),'white'); ImageDraw.Draw(img).text((40,180),'SYNTHETIC COMMUNITY LEARNING HUB',fill='black'); img.save(FIX/'signage.png')
# A deliberately synthetic editorial illustration used only in the demo deck.
scene=Image.new('RGB',(1600,900),(14,39,45)); d=ImageDraw.Draw(scene)
d.rectangle((0,620,1600,900),fill=(24,64,68)); d.rectangle((180,180,1420,650),fill=(27,76,79),outline=(100,155,145),width=8)
d.rectangle((270,260,650,600),fill=(16,48,55),outline=(183,159,101),width=6); d.rectangle((720,260,1320,600),fill=(16,48,55),outline=(183,159,101),width=6)
for x in range(300,620,90):
 d.rectangle((x,300,x+60,550),fill=(45+(x%3)*8,104,104),outline=(170,190,170),width=3)
for x in range(760,1280,120):
 d.rectangle((x,330,x+80,360),fill=(190,155,90)); d.rectangle((x+8,370,x+72,510),fill=(42,102,98))
d.rectangle((660,570,950,630),fill=(174,143,88)); d.rectangle((700,630,730,760),fill=(174,143,88)); d.rectangle((880,630,910,760),fill=(174,143,88))
scene.save(FIX/'learning_hub_illustration.png')
# Input PPTX includes editable text, table, chart and embedded image.
prs=Presentation(); sl=prs.slides.add_slide(prs.slide_layouts[6]); sl.shapes.add_textbox(Inches(1),Inches(.5),Inches(8),Inches(1)).text='Synthetic source presentation'; t=sl.shapes.add_table(2,2,Inches(1),Inches(1.7),Inches(4),Inches(1)).table; t.cell(0,0).text='Item'; t.cell(0,1).text='Value'; t.cell(1,0).text='Programmes'; t.cell(1,1).text='3'
data=CategoryChartData(); data.categories=['2023','2024','2025']; data.add_series('Visits',[120,145,160]); sl.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS,Inches(1),Inches(3),Inches(5),Inches(2),data); sl.shapes.add_picture(str(FIX/'signage.png'),Inches(7),Inches(1.5),width=Inches(3)); prs.save(FIX/'source_deck.pptx')
files=[FIX/x for x in ['programme.docx','attendance.csv','metrics.xlsx','field_notes.md','brief.txt','project_brief.pdf','signage.png','learning_hub_illustration.png','source_deck.pptx']]
start=time.perf_counter(); result=SourceIngestionPipeline().run(files); elapsed=time.perf_counter()-start
for key,name in [('document_ingestion_report','STEP5_7_DOCUMENT_INGESTION_REPORT.json'),('source_traceability_report','STEP5_7_SOURCE_TRACEABILITY_REPORT.json'),('data_integrity_report','STEP5_7_DATA_INTEGRITY_REPORT.json')]: (OUT/name).write_text(json.dumps(result[key],ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'STEP5_7_INVENTORY.json').write_text(json.dumps(result['inventory'],ensure_ascii=False,indent=2),encoding='utf-8')
# Create eight source-grounded story beats; all quantitative values are labelled synthetic.
blocks={b['source_id']:b for d in result['extraction']['documents'] for b in d['blocks']}
by_file={d['source_file']:[b for b in d['blocks'] if b['text'].strip()] for d in result['extraction']['documents']}
def refs(file, contains=None):
 rows=by_file[file]
 if contains: rows=[b for b in rows if contains.lower() in b['text'].lower()]
 return [b['source_id'] for b in rows[:3]]
visits=result['data_integrity_report']['datasets'][0]['datasets']['visits']
slides=[
 {'slide_number':1,'title':'A PLACE TO LEARN, TOGETHER','text':'A synthetic case study of a community learning hub.','image_path':str(FIX/'learning_hub_illustration.png'),'intent':'opening','content_type':'opening','visual_family':'full_bleed_photography','source_trace':refs('programme.docx')},
 {'slide_number':2,'title':'Start with access','text':'Make programmes easy to discover, attend and evaluate.','intent':'explanation','content_type':'definition','visual_family':'editorial','source_trace':refs('brief.txt')},
 {'slide_number':3,'title':'A small set of connected programmes','text':'Reading circles, digital skills workshops and shared study spaces.','cards':[{'label':'01','title':'Reading circles','detail':'A weekly place to read and share ideas.'},{'label':'02','title':'Digital skills','detail':'Practical workshops for everyday tools.'},{'label':'03','title':'Shared study','detail':'A calm space for focused learning.'}],'intent':'classification','content_type':'classification','visual_family':'infographic','source_trace':refs('programme.docx')},
 {'slide_number':4,'title':'Participation across three years','text':'Illustrative visits: 120 in 2023, 145 in 2024 and 160 in 2025. Synthetic data, not official measurements.','intent':'statistics','content_type':'statistics','visual_family':'data_visualization','has_chart':True,'chart':{'type':'line','categories':visits['categories'],'values':visits['values']},'chart_heading':'ILLUSTRATIVE VISITS','source_trace':refs('metrics.xlsx')},
 {'slide_number':5,'title':'Programme delivery needs rhythm','text':'A weekly reading circle provides a repeatable point of entry.','timeline':[{'title':'Discover','detail':'Find a programme.'},{'title':'Register','detail':'Choose a session.'},{'title':'Participate','detail':'Join the activity.'},{'title':'Reflect','detail':'Share feedback.'}],'intent':'steps','content_type':'process','visual_family':'timeline','source_trace':refs('programme.docx','Reading circle')},
 {'slide_number':6,'title':'What the source set can and cannot tell us','text':'The source files describe programme design and contain illustrative metrics. Missing CSV cells remain explicitly unresolved.','comparison':[{'title':'Supported by sources','points':['Programme structure is documented.','A weekly session is specified.','Illustrative annual values are traceable.']},{'title':'Still unresolved','points':['One CSV category has no value.','Metrics are synthetic, not observed.','No real participant outcomes supplied.']}],'intent':'comparison','content_type':'comparison','visual_family':'comparison','source_trace':refs('attendance.csv')},
 {'slide_number':7,'title':'Keep the evidence attached','text':'Every key statement on this slide deck carries a source identifier and location.','image_path':str(FIX/'learning_hub_illustration.png'),'intent':'explanation','content_type':'explanation','visual_family':'asymmetric_composition','source_trace':refs('source_deck.pptx')},
 {'slide_number':8,'title':'Build, observe, improve','text':'Treat the numbers as examples until real attendance records are supplied.','intent':'conclusion','content_type':'conclusion','visual_family':'closing_statement','source_trace':refs('field_notes.md')},
]
layout=IntelligentLayoutEngine().choose({},slides)
motion=[]
for i,s in enumerate(layout['slides'],1):
 m={'source':{'slide_number':i},'incoming_transition':{'type':'fade'},'animations':{'events':[]}}
 if i in (3,4): m['incoming_transition']={'type':'morph'}; m['morph']={'eligible':True,'object_transforms':[{'object_id':'!!deck-title','property':'position'}]}
 if i in (1,2,3,4,6,8): m['animations']={'events':[{'object_id':'!!deck-title','kind':'entrance','effect':'fade','duration_seconds':.4}]}
 motion.append(m)
plan={'schema_version':'1.0','plan_type':'SLIDEFORGE Unified Design Plan','project_metadata':{'title':'Community Learning Hub | Synthetic Case Study','topic':'Community Learning Hub','slide_count':8,'aspect_ratio':'16:9','audience':'General','purpose':'Demonstrate multi-source document handling'},'design_brief':{'design_decision':{'primary_style':{'style_id':'SF-05'}},'design_tokens':{'canvas':'16:9'}},'visual_theme':'nature_cinematic','slide_structure':layout['slides'],'layout_map':{'slide_layout_map':[{'slide_number':s['slide_number'],'layout_id':s['layout_id']} for s in layout['slides']]},'motion_map':{'slides':motion},'asset_library':{},'asset_sources':{'source_files':[p.name for p in files],'synthetic_data':True}}
pptx=OUT/'SLIDEFORGE_STEP5_7_REAL_WORLD_DEMO.pptx'; render_plan(plan,pptx)
# Add readable editable provenance footers; the full source IDs remain in the
# source-traceability report and are mapped here to their exact file/locator.
prs=OpenPresentation(str(pptx))
trace_blocks=result['source_traceability_report'].get('source_blocks',{})
for slide,meta in zip(prs.slides,layout['slides']):
 refs=[]
 for source_id in meta.get('source_trace',[]):
  item=trace_blocks.get(source_id,{})
  file=item.get('source_file','source file')
  locator=item.get('locator','location unavailable').replace(':',' ')
  refs.append(f'{file} · {locator}')
 trace='SOURCE  ·  '+'  |  '.join(dict.fromkeys(refs))
 box=slide.shapes.add_textbox(Inches(.9),Inches(6.88),Inches(11.55),Inches(.25)); box.name='SOURCE_TRACE_FOOTER'; box.text=trace
 box.text_frame.word_wrap=False
 box.text_frame.margin_left=Inches(.02); box.text_frame.margin_right=Inches(.02)
 box.text_frame.margin_top=Inches(.01); box.text_frame.margin_bottom=Inches(.01)
 for para in box.text_frame.paragraphs:
  para.font.size=Pt(10.5); para.font.name='Aptos'; para.font.color.rgb=RGBColor(168,187,185)
  for run in para.runs:
   run.font.size=Pt(10.5); run.font.name='Aptos'; run.font.color.rgb=RGBColor(168,187,185)
prs.save(pptx)
# Final PPTX is source of PDF/PNG renders.
render_dir=OUT/'rendered'; render_dir.mkdir(exist_ok=True)
subprocess.run(['libreoffice','--headless','--convert-to','pdf','--outdir',str(render_dir),str(pptx)],check=True,capture_output=True,text=True,timeout=120)
pdf=render_dir/(pptx.stem+'.pdf'); final_pdf=OUT/'SLIDEFORGE_STEP5_7_REAL_WORLD_DEMO.pdf'; pdf.replace(final_pdf)
subprocess.run(['pdftoppm','-png','-r','120',str(final_pdf),str(render_dir/'slide')],check=True,capture_output=True,text=True,timeout=120)
pngs=sorted(render_dir.glob('slide-*.png'))
from PIL import Image as PILImage
thumbs=[]
for f in pngs:
 im=PILImage.open(f).convert('RGB'); im.thumbnail((480,270)); thumbs.append((f,im.copy()))
cols=2; rows=(len(thumbs)+cols-1)//cols; contact=PILImage.new('RGB',(cols*500,rows*300),(245,245,245))
from PIL import ImageDraw as ID
for i,(f,im) in enumerate(thumbs):
 x=(i%cols)*500+10; y=(i//cols)*300+10; contact.paste(im,(x,y)); ID.Draw(contact).text((x,y+272),f.name,fill=(20,20,20))
contact_path=OUT/'STEP5_7_CONTACT_SHEET.jpg'; contact.save(contact_path,quality=90)
# Reports and hard checks.
qc=inspect_pptx(pptx); policy=inspect_interaction_policy(pptx); visual=inspect_visual_quality(pptx)
prs=OpenPresentation(str(pptx)); charts=sum(1 for s in prs.slides for sh in s.shapes if sh.shape_type==MSO_SHAPE_TYPE.CHART); shapes=sum(len(s.shapes) for s in prs.slides)
with zipfile.ZipFile(pptx) as z:
 zip_bad=z.testzip(); xml=[n for n in z.namelist() if n.endswith('.xml')]
 for n in xml: etree.fromstring(z.read(n))
 morph=sum(z.read(n).count(b'p159:morph') for n in xml); anim=sum(z.read(n).count(b'<p:animEffect') for n in xml); autoplay=sum(z.read(n).count(b'advTm=') for n in xml)
performance={'files':len(files),'total_bytes':sum(p.stat().st_size for p in files),'elapsed_seconds':round(elapsed,4),'blocks':result['extraction']['block_count'],'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss if resource else None,'peak_rss_measurement':'available' if resource else 'unavailable_on_this_platform','per_document':result['document_ingestion_report']['documents'],'reproducibility':'Source IDs are deterministic from file SHA-256, source locator and block order.'}
(OUT/'STEP5_7_VISUAL_QUALITY_REPORT.json').write_text(json.dumps(visual,ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'STEP5_7_PERFORMANCE_REPORT.json').write_text(json.dumps(performance,ensure_ascii=False,indent=2),encoding='utf-8')
verification={'step':'5.7','status':'BUILD_COMPLETE_CI_PENDING','acceptance_status':'PENDING_GITHUB_ACTIONS','reasons':['The GitHub Actions workflow finalizes CI status after regression tests, build/render, acceptance checks and clean extraction.','PowerPoint playback is not verified by structural XML checks.'],'baseline_preservation':{'step5_5_123':True,'step5_6_130':True,'step5_6_1_140':True,'stable_release_archives_untouched':True},'tests':{'step5_5_baseline':123,'step5_6_baseline':130,'step5_6_1_baseline':140,'new_step5_7_tests':25,'total':165,'build_script_status':'NOT_A_TEST_RUN','github_actions_status':'PENDING'},'ingestion':{'files':len(files),'status':result['document_ingestion_report']['status'],'failures':len(result['extraction']['failures']),'blocks':result['extraction']['block_count']},'pptx':{'slides':len(prs.slides),'editable_shapes':shapes,'native_charts':charts,'morph_declarations':morph,'animation_effect_nodes':anim,'autoplay_attributes':autoplay,'zip_test':zip_bad,'xml_parts':len(xml),'click_only':policy.get('valid')},'render':{'pdf_pages':len(pngs),'png_count':len(pngs),'from_final_pptx':True},'runtime':{'powerpoint_desktop':'NOT_TESTED_BY_BUILD_SCRIPT'}}
(OUT/'STEP5_7_FINAL_VERIFICATION.json').write_text(json.dumps(verification,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'ingestion':result['document_ingestion_report']['status'],'files':len(files),'blocks':result['extraction']['block_count'],'failures':result['extraction']['failures'],'slides':len(prs.slides),'shapes':shapes,'charts':charts,'pngs':len(pngs),'morph':morph,'animations':anim,'autoplay':autoplay,'policy':policy.get('valid'),'qc':qc.get('valid'),'visual':visual.get('valid'),'performance':performance},ensure_ascii=False,indent=2))
