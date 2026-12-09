from __future__ import annotations
import hashlib, json, shutil, subprocess, sys, zipfile
from pathlib import Path
from collections import Counter
from lxml import etree
from pptx import Presentation
from pypdf import PdfReader
from PIL import Image, ImageOps, ImageDraw
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from slideforge.pptx_builder.visual_quality import inspect_visual_quality
from slideforge.pptx_builder.interaction import inspect_interaction_policy
OUT=ROOT/'output'; R=OUT/'step5_6_rendered'; R.mkdir(parents=True,exist_ok=True)
PPTX=OUT/'SLIDEFORGE_STEP5_6_DEMO.pptx'
# Promote the just-built Step 5.5 demo inside the isolated Step 5.6 worktree.
source=OUT/'SLIDEFORGE_STEP5_5_CONTENT_STORYTELLING_DEMO.pptx'
if not source.is_file(): raise SystemExit('Built source PPTX missing')
shutil.copy2(source,PPTX)
sha_before=hashlib.sha256(PPTX.read_bytes()).hexdigest()
prs=Presentation(str(PPTX))
if len(prs.slides)<15: raise SystemExit('Demo must contain at least 15 slides')
shape_count=sum(len(s.shapes) for s in prs.slides)
chart_count=sum(1 for s in prs.slides for sh in s.shapes if sh.has_chart)
picture_count=sum(1 for s in prs.slides for sh in s.shapes if sh.shape_type==13)
editable_text_shapes=sum(1 for s in prs.slides for sh in s.shapes if getattr(sh,'has_text_frame',False) and sh.text_frame.text.strip())
with zipfile.ZipFile(PPTX) as z:
    bad=z.testzip()
    if bad: raise SystemExit(f'PPTX ZIP CRC failure: {bad}')
    names=z.namelist(); xml_names=[n for n in names if n.endswith('.xml')]
    for name in xml_names: etree.fromstring(z.read(name))
    slide_xml=[n for n in xml_names if n.startswith('ppt/slides/slide')]
    morph=sum(len(etree.fromstring(z.read(n)).xpath('.//*[local-name()="morph"]')) for n in slide_xml)
    anim=sum(len(etree.fromstring(z.read(n)).xpath('.//*[local-name()="animEffect"]')) for n in slide_xml)
    media=[n for n in names if n.startswith('ppt/media/')]
    audio_video=[n for n in media if Path(n).suffix.lower() in {'.mp3','.wav','.m4a','.mp4','.mov','.avi'}]
interaction=inspect_interaction_policy(PPTX)
layout_audit=OUT/'STEP5_5_SLIDE_DESIGN_AUDIT.json'
visual=inspect_visual_quality(PPTX,layout_audit)
if R.exists():
    for p in R.iterdir():
        if p.is_file(): p.unlink()
cmd=['libreoffice','-env:UserInstallation=file:///tmp/slideforge_step56_lo_profile','--headless','--convert-to','pdf','--outdir',str(R),str(PPTX)]
run=subprocess.run(cmd,capture_output=True,text=True,timeout=180)
if run.returncode!=0: raise SystemExit(f'LibreOffice render failed: {run.stderr}')
pdf=R/(PPTX.stem+'.pdf')
if not pdf.is_file(): raise SystemExit('Rendered PDF missing')
subprocess.run(['pdftoppm','-png','-r','120',str(pdf),str(R/'slide')],check=True,capture_output=True,text=True,timeout=180)
pngs=sorted(R.glob('slide-*.png'))
if len(pngs)!=len(prs.slides): raise SystemExit(f'PNG count mismatch: {len(pngs)} vs {len(prs.slides)}')
# Contact sheet is derived from the exact PNG render set.
thumbs=[]
for p in pngs:
    im=Image.open(p).convert('RGB'); im.thumbnail((480,270))
    tile=Image.new('RGB',(500,300),'#e9eef0'); tile.paste(im,((500-im.width)//2,8))
    ImageDraw.Draw(tile).text((12,280),p.stem,fill='#17232b')
    thumbs.append(tile)
cols=3; rows=(len(thumbs)+cols-1)//cols
sheet=Image.new('RGB',(cols*500,rows*300),'#dfe6e8')
for i,im in enumerate(thumbs): sheet.paste(im,((i%cols)*500,(i//cols)*300))
contact=OUT/'STEP5_6_CONTACT_SHEET.jpg'; sheet.save(contact,quality=90)
pdf_pages=len(PdfReader(str(pdf)).pages)
sha_after=hashlib.sha256(PPTX.read_bytes()).hexdigest()
if sha_before!=sha_after: raise SystemExit('PPTX changed during rendering; source consistency failure')
checks={
 'pptx_reopens':True,'pptx_zip_integrity':bad is None,'all_xml_well_formed':True,
 'slides_at_least_15':len(prs.slides)>=15,'native_charts_preserved':chart_count==3,
 'editable_text_objects_present':editable_text_shapes>0,'editable_shapes_present':shape_count>0,
 'embedded_images_present':picture_count>0 and len(media)>0,'not_flattened':picture_count<shape_count,
 'pdf_pages_match_slides':pdf_pages==len(prs.slides),'png_count_match_slides':len(pngs)==len(prs.slides),
 'same_pptx_render_source':sha_before==sha_after,'click_only_policy':interaction['valid'],
 'no_audio_video_media':not audio_video,'no_timed_advancement':not any(x['timed_advance'] for x in interaction['slides']),
 'visual_quality_valid':visual['valid'],'visual_quality_score_at_least_90':visual['score']>=90,
 'morph_declarations_preserved':morph>=1,'animation_nodes_present':anim>=1}
valid=all(checks.values())
report={
 'release':'SLIDEFORGE AI STEP 5.6','status':'LOCAL_CHECKS_PASS_EXTERNAL_CI_BLOCKED' if valid else 'NOT_ACCEPTED', 'valid':valid, 'acceptance_status':'BLOCKED_EXTERNAL_CI',
 'baseline':{'source_zip_sha256':'fa83cff553d7b250399fa55df902250bc1e823aa63c88ea877a144b14e00eace','regression_tests_required':123,'github_actions_run':'48087034551','attempt':'3','run_url':'https://github.com/son911990-alt/sondz1705/actions/runs/48087034551','run_status':'completed','run_conclusion':'success','python_version':'3.13.18','clean_install_verified':True,'regression_tests_passed':123,'baseline_artifact_id':'16182329729','baseline_artifact_sha256':'e0aab61a2e28fcd0eb82245c7c14d9a39cbf7b781211075834360341e2172319','baseline_artifact_contents_verified':True,'baseline_source_untouched':True},
 'ci_deployment':{'status':'BLOCKED_PERMISSION_403','target_branch':'ci/step-5-6-product-hardening','branch_creation':'FAILED: 403 Resource not accessible by integration','actions_run_id':None,'actions_run_url':None,'workflow_file_prepared_locally':True,'main_modified':False,'source_asset_uploaded':False},
 'pptx':{'file':PPTX.name,'sha256':sha_after,'slides':len(prs.slides),'editable_shapes':shape_count,'editable_text_shapes':editable_text_shapes,'native_editable_charts':chart_count,'picture_shapes':picture_count,'xml_parts':len(xml_names),'slide_xml_parts':len(slide_xml),'morph_transition_declarations':morph,'animation_effect_nodes':anim,'embedded_media_parts':media,'audio_video_parts':audio_video},
 'visual_quality':visual,'interaction_policy':interaction,
 'render':{'renderer':'LibreOffice','pdf':pdf.name,'pdf_pages':pdf_pages,'png_count':len(pngs),'png_files':[p.name for p in pngs],'contact_sheet':contact.name,'rendered_from_pptx_sha256':sha_before},
 'checks':checks,
 'runtime_limits':{'microsoft_powerpoint_desktop_runtime':'NOT_TESTED','morph_playback':'NOT_TESTED_IN_MICROSOFT_POWERPOINT','animation_playback':'NOT_TESTED_IN_MICROSOFT_POWERPOINT','libreoffice_render':'COMPLETED_STATIC_RENDER_ONLY','github_actions':'NOT_RUN_FROM_THIS_SCRIPT'} }
(OUT/'STEP5_6_VISUAL_QUALITY_REPORT.json').write_text(json.dumps(visual,ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'STEP5_6_FINAL_VERIFICATION.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
# Hash all deliverables; manifest excludes itself to avoid circular hashing.
files=[PPTX,pdf,contact,*pngs,OUT/'STEP5_6_VISUAL_QUALITY_REPORT.json',OUT/'STEP5_6_FINAL_VERIFICATION.json']
manifest={'algorithm':'SHA-256','files':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)}}
(OUT/'STEP5_6_SHA256_MANIFEST.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'valid':valid,'checks':checks,'pptx_sha256':sha_after,'slides':len(prs.slides),'shapes':shape_count,'charts':chart_count,'pdf_pages':pdf_pages,'pngs':len(pngs),'visual_score':visual['score'],'visual_errors':len(visual['errors']),'visual_warnings':len(visual['warnings'])},ensure_ascii=False,indent=2))
if not valid: raise SystemExit('Step 5.6 local verification failed')
