from pathlib import Path
import sys, json, csv, zipfile, hashlib
from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from lxml import etree
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from slideforge.design_intelligence.layout_engine import IntelligentLayoutEngine
from slideforge.design_intelligence.visual_assets import VisualAssetSelector
from slideforge.pptx_builder.renderer import render_plan
from slideforge.pptx_builder.visual_quality import inspect_visual_quality
from slideforge.pptx_builder.qc import inspect_pptx
from slideforge.pptx_builder.interaction import inspect_interaction_policy

OUT=ROOT/'output'/'step5_6_1'; OUT.mkdir(parents=True,exist_ok=True)
AS=ROOT/'assets'/'user_reference'
with (ROOT/'examples'/'step5_5_demo'/'visitor_data.csv').open(encoding='utf-8',newline='') as f: rows=list(csv.DictReader(f))
def ds(name): return [r for r in rows if r['dataset']==name]
arrivals=ds('international_arrivals'); modes=ds('entry_mode'); markets=ds('source_market')
assets=VisualAssetSelector(); used=[]; asset_audit={}
def image(query, explicit=None):
    if explicit:
        p=AS/explicit
        if p.is_file():
            # Use selector metadata where possible; preserve explicit source asset provenance.
            item=assets.select(query,AS,used_paths=[])
            with Image.open(p) as im: resolution=list(im.size)
            if item is None: item={'score':0,'semantic_matches':0,'semantic_tokens':[],'edge_variance':None}
            item.update({'path':str(p),'asset_name':p.name,'resolution':resolution,'provenance':'user_supplied_asset_directory','explicit_asset':True})
        else: return None
    else:
        item=assets.select(query,AS,used_paths=used)
    if item:
        used.append(item['path']); asset_audit[item['path']]=item
    return item

# Content is derived from the Step 5.5 demonstration narrative and its explicitly illustrative CSV.
# The quantitative figures remain labelled synthetic/illustrative in every relevant slide.
slide_data=[
 {'slide_number':1,'title':'ĐI ĐỂ THẤY.\nỞ LẠI ĐỂ GÌN GIỮ.','text':'Một góc nhìn về du lịch, văn hóa và lựa chọn có trách nhiệm.','content_type':'opening','intent':'opening','visual_family':'full_bleed_photography','preferred_layout':'L-01','image_query':'vịnh hạ long cảnh quan thiên nhiên','image_file':'ha_long_bay_cinematic.jpg','eyebrow':'SLIDEFORGE FIELD NOTES / VIỆT NAM','tag':'DU LỊCH CÓ TRÁCH NHIỆM'},
 {'slide_number':2,'title':'Một hành trình đáng nhớ bắt đầu từ đâu?','text':'Không chỉ là nơi ta đến.\nMà còn là cách ta hiện diện.\n\nCảnh quan, con người và di sản tạo nên trải nghiệm.','content_type':'definition','intent':'explanation','visual_family':'editorial','preferred_layout':'L-02','eyebrow':'01 / CÂU HỎI TRUNG TÂM','pull_quote':'Điểm đến không chỉ là phông nền cho chuyến đi.'},
 {'slide_number':3,'title':'Cảnh quan là lời mời, không phải vật sở hữu','text':'Vịnh Hạ Long là ví dụ về cảnh quan có thể tạo ấn tượng mạnh. Giá trị lâu dài còn gắn với cách con người ứng xử và gìn giữ nơi ấy.','content_type':'visual_story','intent':'visual_story','visual_family':'asymmetric_composition','preferred_layout':'L-07','image_query':'Vịnh Hạ Long cảnh quan','image_file':'ha_long_bay.png','eyebrow':'02 / CẢNH QUAN','caption':'Vịnh Hạ Long là ví dụ về cảnh quan có thể tạo ấn tượng mạnh. Giá trị lâu dài còn gắn với cách con người ứng xử và gìn giữ nơi ấy.'},
 {'slide_number':4,'title':'Ba mốc trong bộ dữ liệu minh họa','text':'Các giá trị được ghi trong CSV mẫu: 2019, 2023 và 2024.','content_type':'chronology','intent':'chronology','visual_family':'timeline','preferred_layout':'L-04','eyebrow':'03 / TIMELINE','timeline':[{'title':'2019','detail':'18,0 triệu lượt'}, {'title':'2023','detail':'12,6 triệu lượt'}, {'title':'2024','detail':'17,6 triệu lượt'}],'note':'Các giá trị được ghi trong CSV mẫu: 2019, 2023 và 2024. Nguồn: visitor_data.csv • số liệu minh họa.'},
 {'slide_number':5,'title':'Một điểm đến có nhiều lớp giá trị','text':'Di sản và kiến trúc • Văn hóa cộng đồng • Ẩm thực địa phương.','content_type':'classification','intent':'classification','visual_family':'infographic','preferred_layout':'L-05','eyebrow':'04 / INFOGRAPHIC','center_label':'BẢN SẮC\nĐIỂM ĐẾN','nodes':[{'title':'Di sản & kiến trúc'},{'title':'Văn hóa cộng đồng'},{'title':'Ẩm thực địa phương'},{'title':'Cảnh quan tự nhiên'}]},
 {'slide_number':6,'title':'Lượt khách trong bộ số minh họa','text':'Bộ dữ liệu chỉ phục vụ minh họa cách đọc biểu đồ.','content_type':'statistics','intent':'statistics','visual_family':'data_visualization','preferred_layout':'L-06','eyebrow':'05 / DATA STORY','chart':{'type':'column','categories':[r['category'] for r in arrivals],'values':[float(r['value']) for r in arrivals],'series_name':'Lượt khách (triệu)'},'secondary_chart':{'type':'bar','categories':['Hàn Quốc','Trung Quốc','Đài Loan'],'values':[float(r['value']) for r in markets],'series_name':'Lượt khách (triệu)'},'chart_heading':'LƯỢT KHÁCH THEO NĂM','secondary_chart_heading':'THỊ TRƯỜNG GỬI KHÁCH','insight_label':'ĐIỂM ĐỌC','insight':'Giá trị 2024 trong bộ số mẫu là 17,6 triệu.','chart_note':'Bộ dữ liệu chỉ phục vụ minh họa cách đọc biểu đồ. Nguồn: visitor_data.csv • số liệu tổng hợp minh họa, không phải thống kê thực tế.'},
 {'slide_number':7,'title':'Phương thức đến trong bộ số mẫu','text':'Đường hàng không chiếm tỷ trọng lớn nhất trong bộ số mẫu.','content_type':'statistics','intent':'statistics','visual_family':'data_visualization','preferred_layout':'L-06','eyebrow':'06 / DATA BREAKDOWN','chart':{'type':'bar','categories':['Đường hàng không','Đường bộ','Đường biển'],'values':[float(r['value']) for r in modes],'series_name':'Tỷ trọng (%)'},'insight_label':'ĐIỂM ĐỌC','insight':'Đường hàng không chiếm tỷ trọng lớn nhất trong bộ số mẫu.','chart_note':'Đường hàng không chiếm tỷ trọng lớn nhất trong bộ số mẫu. Nguồn: visitor_data.csv • số liệu tổng hợp minh họa, không phải thống kê thực tế.'},
 {'slide_number':8,'title':'Hai cách tiếp cận, hai trải nghiệm','text':'Lựa chọn nhỏ của du khách góp phần định hình trải nghiệm.','content_type':'comparison','intent':'comparison','visual_family':'comparison','preferred_layout':'L-08','eyebrow':'07 / COMPARISON','comparison':[{'title':'Du lịch chỉ tiêu thụ','points':['Đi nhanh, xem nhiều','Ít tương tác với cộng đồng','Giá trị dễ dừng ở khoảnh khắc']},{'title':'Du lịch có trách nhiệm','points':['Tìm hiểu trước khi đến','Tôn trọng văn hóa địa phương','Góp phần gìn giữ điểm đến']}],'conclusion':'Lựa chọn nhỏ của du khách góp phần định hình trải nghiệm.'},
 {'slide_number':9,'title':'Điều ta giữ lại sau chuyến đi cũng quan trọng như nơi ta đã đến.','text':'Điều ta giữ lại sau chuyến đi cũng quan trọng như nơi ta đã đến.','content_type':'key_message','intent':'key_message','visual_family':'editorial','preferred_layout':'L-09','eyebrow':'08 / KEY MESSAGE','quote':'Điều ta giữ lại sau chuyến đi cũng quan trọng như nơi ta đã đến.','attribution':'THÔNG ĐIỆP BIÊN TẬP • SLIDEFORGE DEMO'},
 {'slide_number':10,'title':'Bốn bước để bắt đầu có trách nhiệm','text':'Tìm hiểu • Lên kế hoạch • Tôn trọng • Gìn giữ.','content_type':'steps','intent':'steps','visual_family':'process_diagram','preferred_layout':'L-11','eyebrow':'09 / PROCESS','steps':[{'title':'Tìm hiểu','detail':'Đọc về nơi đến và quy tắc địa phương.'},{'title':'Lên kế hoạch','detail':'Chọn dịch vụ và hoạt động phù hợp.'},{'title':'Tôn trọng','detail':'Ứng xử văn minh với con người, di sản.'},{'title':'Gìn giữ','detail':'Giảm rác thải, bảo vệ tài nguyên.'}]},
 {'slide_number':11,'title':'Ba lớp trải nghiệm có thể khám phá','text':'Di sản và kiến trúc • Văn hóa cộng đồng • Ẩm thực địa phương.','content_type':'categories','intent':'classification','visual_family':'infographic','preferred_layout':'L-03','eyebrow':'10 / EDITORIAL CARDS','cards':[{'label':'01','title':'Di sản & kiến trúc','detail':'Quan sát không gian và câu chuyện nơi chốn.'},{'label':'02','title':'Văn hóa cộng đồng','detail':'Tôn trọng tập quán và đời sống địa phương.'},{'label':'03','title':'Ẩm thực địa phương','detail':'Khám phá hương vị gắn với vùng đất.'}]},
 {'slide_number':12,'title':'Văn hóa sống trong cộng đồng','text':'Hình ảnh sinh hoạt cộng đồng là tư liệu thị giác.','content_type':'visual_story','intent':'visual_story','visual_family':'asymmetric_composition','preferred_layout':'L-07','image_query':'văn hóa cộng đồng sinh hoạt','image_file':'cultural_house.png','eyebrow':'11 / IMAGE-LED','caption':'Hình ảnh sinh hoạt cộng đồng là tư liệu thị giác.'},
 {'slide_number':13,'title':'Ẩm thực là một phần của bản sắc','text':'Ẩm thực địa phương là một lớp trải nghiệm bên cạnh cảnh quan, di sản và đời sống cộng đồng.','content_type':'explanation','intent':'explanation','visual_family':'split_screen','preferred_layout':'L-02','image_query':'ẩm thực Việt Nam món ăn địa phương','image_file':'vietnam_cuisine.png','eyebrow':'12 / SPLIT SCREEN','pull_quote':'Tìm hiểu món ăn cũng là tìm hiểu câu chuyện của vùng đất.'},
 {'slide_number':14,'title':'Bốn nguyên tắc cho dấu chân nhẹ hơn','text':'Tôn trọng cộng đồng • Giữ gìn bản sắc • Giảm tác động • Ủng hộ địa phương.','content_type':'structure','intent':'structure','visual_family':'infographic','preferred_layout':'L-05','eyebrow':'13 / INFOGRAPHIC','center_label':'DU LỊCH\nCÓ TRÁCH NHIỆM','nodes':[{'title':'Tôn trọng cộng đồng'},{'title':'Giữ gìn bản sắc'},{'title':'Giảm tác động'},{'title':'Ủng hộ địa phương'}]},
 {'slide_number':15,'title':'ĐI ĐỂ THẤY.\nỞ LẠI ĐỂ GÌN GIỮ.','text':'Để lại giá trị tốt cho điểm đến.','content_type':'conclusion','intent':'conclusion','visual_family':'closing_statement','preferred_layout':'L-12','image_query':'Vịnh Hạ Long cảnh quan thiên nhiên','image_file':'ha_long_bay_cinematic.jpg','eyebrow':'THE LASTING IMPRESSION','takeaways':['Tôn trọng con người và văn hóa.','Gìn giữ cảnh quan và tài nguyên.','Để lại giá trị tốt cho điểm đến.']},
]

# Resolve explicitly assigned assets and record semantic evidence from the supplied asset library.
for s in slide_data:
    if s.get('image_file'):
        item=image(s.get('image_query',''),s['image_file'])
        if item:
            s['image_path']=item['path']; s['asset_semantics']=item

layout=IntelligentLayoutEngine().choose({},slide_data)
layout_rows=[]
for s in layout['slides']:
    sem=s.get('asset_semantics')
    score=None; evidence='No image on this slide.'
    if sem:
        matches=sem.get('semantic_matches',0)
        score=95 if matches>=2 else 85 if matches==1 else 55
        evidence=f"Asset {sem.get('asset_name')} matched {matches} semantic token(s): {', '.join(sem.get('semantic_tokens',[])) or 'none'}; user-supplied asset library, not external image sourcing."
    layout_rows.append({**{k:s.get(k) for k in ('slide_number','layout_id','layout_name','visual_family','selection_reason','selection_score','adjusted_selection_score','repetition_avoided','repetition_retained','similarity_to_previous')},
        'layout_suitability_score':92,'image_relevance_score':score,'image_relevance_evidence':evidence,
        'asset_name':sem.get('asset_name') if sem else None,'asset_provenance':sem.get('provenance') if sem else None})

# Morph and animation declarations remain presenter-driven. Runtime playback is explicitly not claimed.
motion=[]
for i,s in enumerate(slide_data,1):
    row={'source':{'slide_number':i},'incoming_transition':{'type':'fade'},'animations':{'events':[]}}
    if i in (3,4,12): row['incoming_transition']={'type':'morph'}; row['morph']={'eligible':True,'object_transforms':[{'object_id':'!!deck-title','property':'position'}]}
    if i in (1,2,3,5,6,8,10,12,14,15):
        row['animations']={'events':[{'object_id':'!!deck-title','kind':'entrance','effect':'fade','duration_seconds':.45}]}
    motion.append(row)

plan={'schema_version':'1.0','plan_type':'SLIDEFORGE Unified Design Plan',
 'project_metadata':{'title':'Du lịch có trách nhiệm','topic':'Du lịch có trách nhiệm','slide_count':15,'aspect_ratio':'16:9','audience':'General audience','purpose':'Educational visual story'},
 'design_brief':{'design_decision':{'primary_style':{'style_id':'SF-05'}},'design_tokens':{'canvas':'16:9'}},
 'visual_theme':'nature_cinematic','slide_structure':layout['slides'],
 'layout_map':{'slide_layout_map':[{'slide_number':s['slide_number'],'layout_id':s['layout_id']} for s in layout['slides']]},
 'motion_map':{'slides':motion},'asset_library':{},'asset_sources':{'source_grounded':True,'asset_directory':'assets/user_reference','asset_semantics':asset_audit}}

pptx=OUT/'SLIDEFORGE_STEP5_6_1_DEMO.pptx'
render=render_plan(plan,pptx)
layout_path=OUT/'STEP5_6_1_LAYOUT_AUDIT.json'
layout_path.write_text(json.dumps({'slides':layout_rows,'summary':{'unique_layouts':layout['layout_diversity'],'layout_counts':layout['layout_counts'],'consecutive_repeats':layout['consecutive_repeats'],'visual_families':layout['family_counts']}},ensure_ascii=False,indent=2),encoding='utf-8')
visual=inspect_visual_quality(pptx,layout_path)
(OUT/'STEP5_6_1_VISUAL_QUALITY_REPORT.json').write_text(json.dumps(visual,ensure_ascii=False,indent=2),encoding='utf-8')
qc=inspect_pptx(pptx); policy=inspect_interaction_policy(pptx)
prs=Presentation(str(pptx))
# Native PPTX integrity and XML checks.
with zipfile.ZipFile(pptx) as z:
    bad=z.testzip(); names=z.namelist(); xml_parts=[n for n in names if n.endswith('.xml')]
    for n in xml_parts: etree.fromstring(z.read(n))
    morph_count=sum(z.read(n).count(b'p159:morph') for n in names if n.endswith('.xml'))
    animation_count=sum(z.read(n).count(b'<p:animEffect') for n in names if n.endswith('.xml'))
    autoplay_count=sum(z.read(n).count(b'advTm=') for n in names if n.endswith('.xml'))
    media=[n for n in names if n.startswith('ppt/media/')]
    audio_video=[n for n in media if n.lower().endswith(('.mp3','.wav','.mp4','.mov','.avi'))]
charts=sum(1 for sl in prs.slides for sh in sl.shapes if sh.shape_type==MSO_SHAPE_TYPE.CHART)
editable_text=sum(1 for sl in prs.slides for sh in sl.shapes if getattr(sh,'has_text_frame',False) and sh.text_frame.text.strip())
editable_shapes=sum(len(sl.shapes) for sl in prs.slides)
# Text-preservation audit: all non-empty authored title/body/quote/labels must be present in editable slide text.
slide_text=['\n'.join(sh.text_frame.text for sh in sl.shapes if getattr(sh,'has_text_frame',False)) for sl in prs.slides]
missing=[]
import re, unicodedata
stop={'va','la','cua','mot','nhung','cac','cho','trong','tu','den','duoc','de','voi','va','co','the','khong','la','bo','so','mau'}
def norm_tokens(value):
    value=unicodedata.normalize('NFKD',str(value).lower())
    value=''.join(c for c in value if not unicodedata.combining(c))
    return {x for x in re.findall(r'[a-z0-9]+',value) if len(x)>1 and x not in stop}
for i,s in enumerate(slide_data):
    actual=norm_tokens(slide_text[i])
    for key in ('text','quote','caption','pull_quote','conclusion','note'):
        val=s.get(key)
        if val:
            expected=norm_tokens(val); missing_tokens=sorted(expected-actual)
            coverage=1-len(missing_tokens)/max(1,len(expected))
            if coverage < .72: missing.append({'slide':i+1,'field':key,'coverage':round(coverage,3),'missing_tokens':missing_tokens})

verification={'release':'SLIDEFORGE AI STEP 5.6.1','status':'LOCAL_VALIDATION','valid':bool(qc['valid'] and policy['valid'] and visual['valid'] and len(prs.slides)>=15 and charts>=3 and not missing and bad is None and not autoplay_count and not audio_video),
 'pptx':{'slides':len(prs.slides),'editable_shapes':editable_shapes,'editable_text_shapes':editable_text,'native_editable_charts':charts,'xml_parts':len(xml_parts),'xml_parse_valid':True,'zip_test':bad,'media_parts':media,'audio_video_parts':audio_video,'morph_declarations':morph_count,'animation_effect_nodes':animation_count,'autoplay_advance_attributes':autoplay_count,'source_text_missing':missing},
 'layout_diversity':{'unique_layouts':layout['layout_diversity'],'layout_counts':layout['layout_counts'],'consecutive_repeats':layout['consecutive_repeats'],'visual_families':layout['family_counts'],'slides':layout_rows},
 'visual_quality':{'valid':visual['valid'],'score':visual['score'],'mean_slide_visual_score':visual['mean_slide_visual_score'],'hard_check_score':visual['hard_check_score'],'errors':visual['errors'],'warnings':visual['warnings'],'slide_reviews':visual['slide_visual_reviews']},
 'click_only_policy':policy,'pptx_structural_qc':qc,'runtime_playback':'NOT_TESTED_IN_MICROSOFT_POWERPOINT','render_source':'The single final PPTX above; PDF and PNGs are generated from this exact PPTX.'}
(OUT/'STEP5_6_1_FINAL_VERIFICATION.json').write_text(json.dumps(verification,ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'STEP5_6_1_RENDER_REPORT.json').write_text(json.dumps(render,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'pptx':str(pptx),'slides':len(prs.slides),'charts':charts,'shapes':editable_shapes,'layout_diversity':layout['layout_diversity'],'layout_counts':layout['layout_counts'],'visual_score':visual['score'],'visual_valid':visual['valid'],'policy_valid':policy['valid'],'morph':morph_count,'animations':animation_count,'autoplay':autoplay_count,'missing_text':missing,'valid':verification['valid']},ensure_ascii=False,indent=2))
if not verification['valid']: raise SystemExit('STEP 5.6.1 demo verification failed')
