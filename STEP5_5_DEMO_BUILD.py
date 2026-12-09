from pathlib import Path
import sys,json,zipfile,hashlib,csv
from lxml import etree
from pptx import Presentation
from pptx.util import Inches,Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
ROOT=Path(__file__).resolve().parent; sys.path.insert(0,str(ROOT/'src'))
from slideforge.pptx_builder.motion import apply_click_animation_sequence, apply_transition
from slideforge.pptx_builder.interaction import enforce_click_to_advance, inspect_interaction_policy
from slideforge.pptx_builder.assets import add_image, add_chart
from slideforge.smart_content import SmartContentAnalyzer
from slideforge.design_intelligence import IntelligentLayoutEngine, DesignQualityEngine, VisualAssetSelector, SmartDataVisualization
from slideforge.content_intelligence import SourceExtractor, ContentIntelligence, StorylinePlanner, SlideComposer, DataIntegrity
OUT=ROOT/'output'; OUT.mkdir(exist_ok=True)
AS=ROOT/'assets/user_reference'
with (ROOT/'examples/step5_5_demo/visitor_data.csv').open(encoding='utf-8',newline='') as _f:
    _rows=list(csv.DictReader(_f))
def _dataset(name): return [r for r in _rows if r['dataset']==name]
ARRIVALS=_dataset('international_arrivals'); ENTRY_MODE=_dataset('entry_mode'); MARKETS=_dataset('source_market')
structured_data=DataIntegrity().load_csv(ROOT/'examples/step5_5_demo/visitor_data.csv')
assert structured_data['all_values_numeric'] and structured_data['all_rows_have_provenance']
prs=Presentation(); prs.slide_width= Inches(13.333333); prs.slide_height= Inches(7.5); blank=prs.slide_layouts[6]
BG='071A22'; PANEL='102B34'; PANEL2='173943'; TEAL='5BC0B2'; GOLD='D8A85B'; WHITE='F3F5F0'; MUTED='A8BBB9'; BLUE='65A9FF'; LINE='2A4B53'

def rect(s,n,x,y,w,h,c,rad=True,line=None):
 sh=s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if rad else MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)); sh.name=n; sh.fill.solid(); sh.fill.fore_color.rgb=RGBColor.from_string(c); sh.line.fill.background() if not line else None
 if line: sh.line.color.rgb=RGBColor.from_string(line)
 return sh

def txt(s,n,t,x,y,w,h,size=18,color=WHITE,bold=False,align=None):
 sh=s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); sh.name=n; tf=sh.text_frame; tf.clear(); tf.word_wrap=True
 tf.margin_left=0; tf.margin_right=0; tf.margin_top=0; tf.margin_bottom=0
 p=tf.paragraphs[0]; p.text=t
 if align is not None:p.alignment=align
 p.font.name='Aptos'; p.font.size=Pt(size); p.font.bold=bold; p.font.color.rgb=RGBColor.from_string(color)
 return sh

def base(title,kicker,idx):
 s=prs.slides.add_slide(blank); s.background.fill.solid(); s.background.fill.fore_color.rgb=RGBColor.from_string(BG)
 txt(s,'!!kicker',kicker.upper(),.72,.32,9,.25,9,TEAL,True)
 txt(s,'!!title',title,.72,.78,11.8,.8,28,WHITE,True)
 txt(s,'!!footer',f'SLIDEFORGE AI  •  VIET NAM TOURISM  •  {idx:02d}/15',.75,7.1,10,.18,9,MUTED,True)
 return s

def anim(s, shapes):
 ev=[{'shape_id':sh.shape_id,'kind':'entrance','effect':effect,'duration_ms':dur} for sh,effect,dur in shapes]
 if ev: apply_click_animation_sequence(s,ev,max_events=24)

def photo(s,path,n,x,y,w,h):
 p=add_image(s,path, Inches(x), Inches(y), Inches(w), Inches(h)); p.name=n; return p

def morph(s): apply_transition(s,{'effect':'morph'},morph_eligible=True)

# Slide 1: cinematic opening
s=prs.slides.add_slide(blank); s.background.fill.solid(); s.background.fill.fore_color.rgb=RGBColor.from_string(BG)
p=photo(s,AS/'ha_long_bay_cinematic.jpg','!!hero',0,0,13.333,7.5)
h=txt(s,'!!hero-title','VIỆT NAM\nĐI ĐỂ HIỂU.\nĐẾN ĐỂ TRÂN TRỌNG.',.95,1.55,8.7,2.6,36,WHITE,True)
sub=txt(s,'!!hero-sub','Một góc nhìn về du lịch, văn hóa và lựa chọn có trách nhiệm',1.02,5.05,8,.7,17,WHITE)
anim(s,[(h,'fade',650),(sub,'fly_in',500)])

# Slide 2: editorial question
s=base('Điều gì làm nên một hành trình đáng nhớ?','01 / THE QUESTION',2)
q=txt(s,'!!question','Không chỉ là nơi ta đến.\nMà còn là cách ta hiện diện.',1.0,2.0,7.2,2.2,31,GOLD,True)
rect(s,'!!question-mark-panel',9.1,1.85,2.8,3.7,PANEL,True,LINE)
txt(s,'!!question-mark','?',9.85,2.25,1.2,1.7,90,TEAL,True,PP_ALIGN.CENTER)
txt(s,'!!question-support','CẢNH QUAN  •  CON NGƯỜI  •  DI SẢN',1.05,5.35,8,.35,11,MUTED,True)
anim(s,[(q,'fade',550)])

# Slide 3: split screen image
s=base('Cảnh quan mở ra câu chuyện','02 / LANDSCAPE',3)
p=photo(s,AS/'ha_long_bay.png','!!landscape-photo',6.3,1.7,6.2,4.9)
t=txt(s,'!!landscape-copy','Vịnh Hạ Long',.95,2.1,4.7,.65,27,GOLD,True)
txt(s,'!!landscape-body','Một điểm đến có thể gây ấn tượng bằng vẻ đẹp. Giá trị lâu dài còn nằm ở cách chúng ta gìn giữ nơi ấy.',.98,3.0,4.8,1.6,17,WHITE)
anim(s,[(p,'zoom',650),(t,'fade',420)])
morph(s)  # Morph bridge from slide 2's persistent title treatment into this split-screen composition.

# Slide 4: photo-led editorial with persistent image for Morph from slide 3
s=base('Từ điểm đến đến trải nghiệm','02 / LANDSCAPE • CONTINUATION',4)
p=photo(s,AS/'ha_long_bay.png','!!landscape-photo',.55,1.45,12.25,5.2)
rect(s,'!!landscape-overlay',.8,5.35,5.2,.9,'071A22',True)
txt(s,'!!landscape-copy','VỊNH HẠ LONG  /  DI SẢN THIÊN NHIÊN',1.05,5.58,4.8,.35,13,WHITE,True)
morph(s)

# Slide 5: image mosaic / destination categories
s=base('Mỗi vùng đất kể một câu chuyện khác nhau','03 / PLACE & IDENTITY',5)
for i,(path,label,x) in enumerate([(AS/'cultural_house.png','DI SẢN & KIẾN TRÚC',.8),(AS/'cultural_gathering.png','VĂN HÓA CỘNG ĐỒNG',4.85),(AS/'vietnam_cuisine.png','ẨM THỰC ĐỊA PHƯƠNG',8.9)]):
 p=photo(s,path,f'!!mosaic-{i}',x,1.85,3.6,3.7)
 txt(s,f'!!mosaic-label-{i}',label,x,5.75,3.5,.4,12,GOLD,True)
 anim(s,[(p,'fade',550)]) if i==0 else None

# Slide 6: timeline chronology
s=base('Các mốc trong bộ dữ liệu minh họa','04 / TIMELINE',6)
rect(s,'!!timeline-line',2.0,3.35,9.1,.06,TEAL,False)
for i,(year,cap) in enumerate([(r['category'],f"{r['value']} triệu lượt khách") for r in ARRIVALS]):
 x=2.0+i*4.55; rect(s,f'!!timeline-dot-{i}',x,3.12,.48,.48,GOLD if i==4 else TEAL,True)
 txt(s,f'!!timeline-year-{i}',year,x-.25,2.25,1.5,.4,16,GOLD,True,PP_ALIGN.CENTER)
 txt(s,f'!!timeline-cap-{i}',cap,x-.45,3.95,1.8,.85,11,WHITE,False,PP_ALIGN.CENTER)
txt(s,'!!timeline-source','Nguồn: visitor_data.csv • bộ số minh họa, không phải thống kê thực tế.',.95,6.35,11,.35,9,MUTED)

# Slide 7: native editable chart, sourced
s=base('Dữ liệu minh họa: lượt khách quốc tế','05 / DATA STORY',7)
txt(s,'!!chart-sub','BỘ SỐ MINH HỌA • KHÔNG PHẢI THỐNG KÊ THỰC TẾ',.95,1.55,7,.35,11,TEAL,True)
chart=add_chart(s,{'type':'column','categories':[r['category'] for r in ARRIVALS],'values':[float(r['value']) for r in ARRIVALS],'series_name':f"Lượt khách ({ARRIVALS[0]['unit']})"}, Inches(.8), Inches(2.0), Inches(7.5), Inches(4.3), [TEAL])
chart.has_legend=False
rect(s,'!!data-callout',9.0,2.4,3.0,2.6,PANEL,True,LINE)
txt(s,'!!data-big','17,6',9.35,2.75,2.2,.9,35,GOLD,True)
txt(s,'!!data-unit','TRIỆU LƯỢT KHÁCH\nNĂM 2024',9.35,3.75,2.3,.8,13,WHITE,True)
txt(s,'!!data-source','Nguồn: visitor_data.csv • bộ số minh họa kế thừa Step 5.4.1; chưa xác minh như thống kê thực tế.',.95,6.55,11.5,.35,9,MUTED)

# Slide 8: transport mode native chart
s=base('Khách quốc tế đến bằng cách nào?','06 / DATA BREAKDOWN',8)
txt(s,'!!mode-sub','TỶ TRỌNG MINH HỌA • KHÔNG PHẢI THỐNG KÊ THỰC TẾ',.95,1.55,8,.35,11,TEAL,True)
add_chart(s,{'type':'bar','categories':[{'air':'Đường hàng không','road':'Đường bộ','sea':'Đường biển'}[r['category']] for r in ENTRY_MODE],'values':[float(r['value']) for r in ENTRY_MODE],'series_name':f"Tỷ trọng ({ENTRY_MODE[0]['unit']})"}, Inches(.85), Inches(2.0), Inches(7.8), Inches(4.25), [GOLD])
rect(s,'!!mode-insight',9.15,2.45,2.7,2.5,PANEL,True,LINE)
txt(s,'!!mode-big','84,4%',9.45,2.9,2.1,.7,30,TEAL,True)
txt(s,'!!mode-copy','đến bằng đường hàng không',9.45,3.75,2.1,.85,13,WHITE)
txt(s,'!!mode-source','Nguồn: visitor_data.csv • bộ số minh họa; không phải thống kê chính thức.',.95,6.55,10,.3,9,MUTED)

# Slide 9: source markets / data visual
s=base('Thị trường gửi khách • dữ liệu minh họa','07 / SOURCE MARKETS',9)
add_chart(s,{'type':'bar','categories':[{'South Korea':'Hàn Quốc','China':'Trung Quốc','Taiwan':'Đài Loan'}[r['category']] for r in MARKETS],'values':[float(r['value']) for r in MARKETS],'series_name':f"Lượt khách ({MARKETS[0]['unit']})"}, Inches(.85), Inches(1.9), Inches(7.8), Inches(4.4), [BLUE])
rect(s,'!!market-note',9.1,2.4,2.8,2.65,PANEL,True,LINE)
txt(s,'!!market-head','TOP 3',9.45,2.8,2,.5,23,GOLD,True)
txt(s,'!!market-body','Hàn Quốc: 4,5 triệu\nTrung Quốc: 3,7 triệu\nĐài Loan: 1,29 triệu',9.45,3.55,2.2,1.25,12,WHITE)
txt(s,'!!market-source','Nguồn: visitor_data.csv • bộ số minh họa; không phải thống kê chính thức.',.95,6.55,10,.3,9,MUTED)

# Slide 10: comparison conceptual, not quantitative
s=base('Hai cách tiếp cận, hai trải nghiệm','08 / COMPARISON',10)
for x,title,items,color in [(.9,'DU LỊCH CHỈ TIÊU THỤ',['Đi nhanh, xem nhiều','Ít tương tác với cộng đồng','Giá trị dễ dừng ở khoảnh khắc'],PANEL),(6.85,'DU LỊCH CÓ TRÁCH NHIỆM',['Tìm hiểu trước khi đến','Tôn trọng văn hóa địa phương','Góp phần gìn giữ điểm đến'], '173F3A')]:
 rect(s,f'!!compare-panel-{x}',x,1.9,5.45,3.9,color,True,LINE)
 txt(s,f'!!compare-title-{x}',title,x+.35,2.25,4.8,.45,15,GOLD,True)
 for j,it in enumerate(items):
  rect(s,f'!!compare-dot-{x}-{j}',x+.4,3.15+j*.78,.18,.18,TEAL,True)
  txt(s,f'!!compare-text-{x}-{j}',it,x+.8,3.05+j*.78,4.2,.5,13,WHITE)
txt(s,'!!compare-note','So sánh định tính để gợi mở lựa chọn; không phải bảng xếp hạng hay số liệu khảo sát.',.95,6.35,11,.35,9,MUTED)

# Slide 11: process diagram
s=base('Một hành trình có trách nhiệm bắt đầu từ đâu?','09 / PROCESS',11)
steps=[('01','TÌM HIỂU','Đọc về nơi đến và quy tắc địa phương.'),('02','LÊN KẾ HOẠCH','Chọn dịch vụ và hoạt động phù hợp.'),('03','TÔN TRỌNG','Ứng xử văn minh với con người, di sản.'),('04','GÌN GIỮ','Giảm rác thải, bảo vệ tài nguyên.')]
for i,(n,h,b) in enumerate(steps):
 x=.8+i*3.15; rect(s,f'!!process-card-{i}',x,2.0,2.75,3.45,PANEL,True,LINE)
 txt(s,f'!!process-num-{i}',n,x+.25,2.3,.7,.5,23,TEAL,True)
 txt(s,f'!!process-head-{i}',h,x+.25,3.05,2.3,.4,14,GOLD,True)
 txt(s,f'!!process-body-{i}',b,x+.25,3.75,2.25,1.15,12,WHITE)
 if i<3: txt(s,f'!!process-arrow-{i}','›',x+2.8,3.2,.3,.5,28,GOLD,True)

# Slide 12: Morph pair 2 image/culture
s=base('Văn hóa không phải phông nền','10 / CULTURE',12)
p=photo(s,AS/'cultural_house.png','!!culture-hero',.85,1.55,7.2,4.9)
t=txt(s,'!!culture-caption','Lắng nghe trước khi ghi hình.',8.55,2.3,3.8,1.1,24,GOLD,True)
txt(s,'!!culture-body','Mỗi cộng đồng có nhịp sống, tri thức và cách gìn giữ bản sắc riêng.',8.55,3.75,3.7,1.2,15,WHITE)
anim(s,[(p,'zoom',600),(t,'fade',450)])

s=base('Tôn trọng bắt đầu từ những điều nhỏ','10 / CULTURE • CONTINUATION',13)
p=photo(s,AS/'cultural_house.png','!!culture-hero',4.65,1.45,8.0,5.25)
rect(s,'!!culture-overlay',.8,2.05,4.4,3.1,PANEL,True,LINE)
txt(s,'!!culture-caption','HỎI TRƯỚC KHI CHỤP.\nLẮNG NGHE TRƯỚC KHI KỂ.',1.15,2.55,3.7,1.35,21,GOLD,True)
txt(s,'!!culture-body','Chia sẻ câu chuyện với bối cảnh và sự tôn trọng.',1.15,4.35,3.65,.65,13,WHITE)
morph(s)

# Slide 14: infographic conceptual, no fabricated values
s=base('Bốn nguyên tắc cho dấu chân nhẹ hơn','11 / INFOGRAPHIC',14)
center=rect(s,'!!principle-center',5.55,2.65,2.15,1.35,TEAL,True)
txt(s,'!!principle-center-text','DU LỊCH\nCÓ TRÁCH NHIỆM',5.78,2.95,1.7,.65,13,BG,True,PP_ALIGN.CENTER)
principles=[('CON NGƯỜI','Tôn trọng cộng đồng'),('VĂN HÓA','Giữ gìn bản sắc'),('THIÊN NHIÊN','Giảm tác động'),('KINH TẾ','Ưu tiên giá trị địa phương')]
coords=[(.9,1.9),(9.5,1.9),(.9,4.8),(9.5,4.8)]
for i,((h,b),(x,y)) in enumerate(zip(principles,coords)):
 rect(s,f'!!principle-{i}',x,y,2.9,1.05,PANEL,True,LINE)
 txt(s,f'!!principle-head-{i}',h,x+.2,y+.15,2.5,.3,13,GOLD,True)
 txt(s,f'!!principle-body-{i}',b,x+.2,y+.55,2.5,.3,11,WHITE)

# Slide 15: closing statement
s=prs.slides.add_slide(blank); s.background.fill.solid(); s.background.fill.fore_color.rgb=RGBColor.from_string(BG)
p=photo(s,AS/'ha_long_bay_cinematic.jpg','!!closing-image',0,0,13.333,7.5)
h=txt(s,'!!closing-head','ĐI ĐỂ THẤY.\nỞ LẠI ĐỂ GÌN GIỮ.',1.0,2.0,9.7,1.7,36,WHITE,True)
t=txt(s,'!!closing-sub','Một hành trình đẹp là hành trình để lại giá trị tốt.',1.05,4.65,8.6,.55,17,GOLD,True)
anim(s,[(h,'fade',650),(t,'wipe',450)])

# Step 5.5 evidence-first source extraction, analysis, storyline and composition.
DEMO_SRC=ROOT/'examples/step5_5_demo'
extracted=SourceExtractor().extract_many([DEMO_SRC/'narrative_source.md', DEMO_SRC/'visitor_data.csv'])
content_inventory=ContentIntelligence().analyze(extracted)
# Each beat is a distinct communication purpose; all text and values are source-block linked.
beats=[
 {'role':'opening','intent':'opening','key_message':'Một hành trình đáng nhớ còn phụ thuộc vào cách ta hiện diện.','source_block_ids':['narrative_source:B001','narrative_source:B002'],'layout_family':'full_bleed_or_editorial'},
 {'role':'context','intent':'question','key_message':'Giá trị hành trình vượt ra ngoài việc chỉ đến một nơi.','source_block_ids':['narrative_source:B002'],'layout_family':'editorial_story'},
 {'role':'context','intent':'landscape','key_message':'Cảnh quan là một phần của câu chuyện điểm đến.','source_block_ids':['narrative_source:B003'],'layout_family':'image_story'},
 {'role':'context','intent':'experience','key_message':'Trải nghiệm được tạo nên từ nhiều lớp bản sắc địa phương.','source_block_ids':['narrative_source:B004'],'layout_family':'image_story'},
 {'role':'key_points','intent':'place_identity','key_message':'Di sản, cộng đồng và ẩm thực tạo nên bản sắc điểm đến.','source_block_ids':['narrative_source:B005','narrative_source:B006','narrative_source:B007'],'layout_family':'infographic'},
 {'role':'chronology','intent':'timeline','key_message':'Ba mốc minh họa cho thấy cách kể chuyện từ một chuỗi dữ liệu.','source_block_ids':['narrative_source:B008','visitor_data:B002','visitor_data:B003','visitor_data:B004'],'layout_family':'timeline'},
 {'role':'evidence','intent':'arrivals_data','key_message':'Trong bộ dữ liệu minh họa, giá trị năm 2024 là 17,6 triệu lượt.','source_block_ids':['narrative_source:B009','visitor_data:B002','visitor_data:B003','visitor_data:B004'],'layout_family':'data_visualization'},
 {'role':'evidence','intent':'entry_mode','key_message':'Trong bộ dữ liệu minh họa, đường hàng không có tỷ trọng cao nhất.','source_block_ids':['narrative_source:B010','visitor_data:B005','visitor_data:B006','visitor_data:B007'],'layout_family':'data_visualization'},
 {'role':'evidence','intent':'source_markets','key_message':'Bộ dữ liệu minh họa có ba thị trường: Hàn Quốc, Trung Quốc và Đài Loan.','source_block_ids':['narrative_source:B011','visitor_data:B008','visitor_data:B009','visitor_data:B010'],'layout_family':'data_visualization'},
 {'role':'analysis','intent':'comparison','key_message':'Tiêu thụ điểm đến và tiếp cận có trách nhiệm là hai khung suy nghĩ khác nhau.','source_block_ids':['narrative_source:B012'],'layout_family':'comparison'},
 {'role':'action','intent':'process','key_message':'Tìm hiểu, lên kế hoạch, tôn trọng và gìn giữ tạo thành một quy trình hành động.','source_block_ids':['narrative_source:B013','narrative_source:B014','narrative_source:B015','narrative_source:B016'],'layout_family':'process_diagram'},
 {'role':'context','intent':'culture','key_message':'Văn hóa cộng đồng cần được tôn trọng, không biến thành phông nền.','source_block_ids':['narrative_source:B006'],'layout_family':'image_story'},
 {'role':'action','intent':'respect','key_message':'Tôn trọng không gian sống và quy tắc địa phương.','source_block_ids':['narrative_source:B015'],'layout_family':'image_story'},
 {'role':'implication','intent':'principles','key_message':'Bốn nguyên tắc kết nối con người, văn hóa, thiên nhiên và kinh tế địa phương.','source_block_ids':['narrative_source:B017'],'layout_family':'infographic'},
 {'role':'conclusion','intent':'closing','key_message':'Hành trình tốt nên để lại giá trị tích cực cho nơi ta ghé thăm.','source_block_ids':['narrative_source:B018'],'layout_family':'closing_statement'},
]
storyline=StorylinePlanner().plan(content_inventory,audience='Học sinh, giáo viên và người quan tâm du lịch',purpose='inform',title='Việt Nam: đi để hiểu, đến để trân trọng',story_beats=beats,max_slides=15)
composition=SlideComposer().compose(storyline,content_inventory)
data_integrity_checks={name:DataIntegrity().validate_chart({'categories':structured_data['datasets'][name]['categories'],'values':structured_data['datasets'][name]['values']},structured_data['datasets'][name]) for name in structured_data['datasets']}
assert all(x['valid'] for x in data_integrity_checks.values())
assert all(x['synthetic'] for x in data_integrity_checks.values())
assert len(prs.slides)==15 and composition['slide_count']==15
assert composition['all_slides_traced'] and storyline['no_unsupported_claims']
# Bind source IDs into PPTX as a discreet, editable provenance footer on every slide.
for idx, sl in enumerate(prs.slides):
 refs=composition['slides'][idx]['source_trace']
 source_line='SOURCE TRACE: '+', '.join(refs)
 sh=sl.shapes.add_textbox(Inches(8.3), Inches(7.22), Inches(4.5), Inches(.16))
 sh.name=f'SOURCE_TRACE_{idx+1:02d}'
 tf=sh.text_frame; tf.clear(); tf.word_wrap=False
 tf.margin_left=0; tf.margin_right=0; tf.margin_top=0; tf.margin_bottom=0
 pp=tf.paragraphs[0]; pp.text=source_line; pp.alignment=PP_ALIGN.RIGHT
 pp.font.name='Aptos'; pp.font.size=Pt(5.5); pp.font.color.rgb=RGBColor.from_string(MUTED)

# Image asset catalog: only source assets actually used by the presentation.
import hashlib
from PIL import Image
asset_names=['ha_long_bay_cinematic.jpg','ha_long_bay.png','cultural_house.png','cultural_gathering.png','vietnam_cuisine.png']
asset_catalog=[]
for name in asset_names:
 ap=AS/name
 with Image.open(ap) as im: dims=list(im.size)
 asset_catalog.append({'asset_id':name,'path':str(ap.relative_to(ROOT)),'sha256':hashlib.sha256(ap.read_bytes()).hexdigest(),'dimensions_px':dims,'role':'visual_evidence_or_context','rights_status':'source_bundle_reference_asset; license_not_independently_verified'})

# enforce presenter-controlled advance and export
policy=enforce_click_to_advance(prs)
out=OUT/'SLIDEFORGE_STEP5_5_CONTENT_STORYTELLING_DEMO.pptx'; prs.save(out)
# Smart-analysis/layout/quality benchmark input: explicit source facts + qualitative sections
source_text='''Du lịch Việt Nam đang phục hồi. Năm 2019 Việt Nam đón 18,0 triệu lượt khách quốc tế. Năm 2023 đón 12,6 triệu lượt. Năm 2024 đón 17,6 triệu lượt khách quốc tế, tăng 39,5% so với năm 2023.\n\nNăm 2024, khách đến bằng đường hàng không chiếm 84,4%, đường bộ 14,2% và đường biển 1,4%.\n\nThị trường gửi khách lớn gồm Hàn Quốc 4,5 triệu lượt, Trung Quốc 3,7 triệu lượt và Đài Loan 1,29 triệu lượt.\n\nDu lịch có trách nhiệm cần tôn trọng cộng đồng, gìn giữ văn hóa, giảm tác động lên thiên nhiên và ưu tiên giá trị địa phương.\n\nQuy trình: tìm hiểu trước chuyến đi, lên kế hoạch phù hợp, tôn trọng quy tắc địa phương, gìn giữ tài nguyên.'''
analysis=SmartContentAnalyzer().analyze(source_text,audience='Học sinh, giáo viên và người quan tâm du lịch',purpose='inform',title='Du lịch Việt Nam: đi để hiểu, đến để trân trọng')
slide_plan=[
 {'title':'Mở đầu','intent':'opening','content_type':'one_big_idea','full_bleed':True,'image_path':'ha_long_bay_cinematic.jpg'},
 {'title':'Câu hỏi dẫn chuyện','text':'Điều gì làm nên một hành trình đáng nhớ?','minimal':True},
 {'title':'Cảnh quan','text':'Vịnh Hạ Long và giá trị cảnh quan','image_path':'ha_long_bay.png'},
 {'title':'Trải nghiệm','text':'Một điểm đến, nhiều góc nhìn','image_path':'ha_long_bay.png'},
 {'title':'Các câu chuyện địa phương','cards':['Di sản','Cộng đồng','Ẩm thực']},
 {'title':'Các cột mốc phục hồi','dates':['2019','2020–21','2022','2023','2024']},
 {'title':'Lượt khách quốc tế','chart':{'categories':['2019','2023','2024'],'values':[18.0,12.6,17.6]}},
 {'title':'Phương tiện nhập cảnh','chart':{'categories':['Air','Road','Sea'],'values':[84.4,14.2,1.4]}},
 {'title':'Thị trường gửi khách','chart':{'categories':['Korea','China','Taiwan'],'values':[4.5,3.7,1.29]}},
 {'title':'So sánh cách tiếp cận','comparison':True},
 {'title':'Quy trình','steps':['Tìm hiểu','Lên kế hoạch','Tôn trọng','Gìn giữ']},
 {'title':'Văn hóa','image_path':'cultural_gathering.png'},
 {'title':'Lắng nghe','text':'Tôn trọng cộng đồng địa phương','image_path':'cultural_gathering.png'},
 {'title':'Nguyên tắc','cards':['Con người','Văn hóa','Thiên nhiên','Kinh tế']},
 {'title':'Kết luận','closing':True,'minimal':True},
]
# Explicitly bind the visual family and registry layout to the actual composition in the demo.
# These are design decisions, not cosmetic metadata overrides.
layout_contracts = [
 ('full_bleed_photography','L-13','photography'),
 ('split_screen','L-02','question'),
 ('asymmetric_composition','L-07','image_story'),
 ('asymmetric_composition','L-07','photo_narrative'),
 ('infographic','L-03','categories'),
 ('timeline','L-04','timeline'),
 ('data_visualization','L-06','data'),
 ('data_visualization','L-06','data'),
 ('data_visualization','L-06','data'),
 ('comparison','L-08','comparison'),
 ('process_diagram','L-11','process'),
 ('asymmetric_composition','L-07','image_story'),
 ('asymmetric_composition','L-07','image_story'),
 ('infographic','L-05','relationship'),
 ('closing_statement','L-14','closing_statement'),
]
for slide_spec, (family, layout_id, content_type) in zip(slide_plan, layout_contracts):
    slide_spec['visual_family'] = family
    slide_spec['preferred_layout'] = layout_id
    slide_spec['content_type'] = content_type
quality_engine=DesignQualityEngine()
repaired_plan, repair_log=quality_engine.repair(slide_plan)
layout=IntelligentLayoutEngine().choose(analysis,repaired_plan)
quality=quality_engine.evaluate(layout['slides'])
quality['repair_log']=repair_log
quality['auto_repair_applied']=bool(repair_log)
asset_selection=VisualAssetSelector().select_many(['vịnh biển cảnh quan','văn hóa kiến trúc di sản','ẩm thực món ăn'],AS)
chart_engine=SmartDataVisualization()
chart_recommendations=[chart_engine.recommend({'categories':[r['category'] for r in ARRIVALS],'values':[float(r['value']) for r in ARRIVALS]},ordered=True), chart_engine.recommend({'categories':[r['category'] for r in ENTRY_MODE],'values':[float(r['value']) for r in ENTRY_MODE]}), chart_engine.recommend(None,conceptual=True)]
report={'release':'SLIDEFORGE AI STEP 5.5','pptx':str(out),'slide_count':len(prs.slides),'editable_shapes':sum(len(s.shapes) for s in prs.slides),
 'content_extraction':extracted,'content_analysis':content_inventory,'storyline_plan':storyline,'slide_composition':composition,'data_integrity':{'source':structured_data,'chart_checks':data_integrity_checks,'classification':'SYNTHETIC_ILLUSTRATIVE_NOT_OFFICIAL_STATISTICS'},'asset_catalog':asset_catalog,
 'slide_source_audit':[{'slide_number':i+1,'slide_id':s['slide_id'],'role':s['role'],'intent':s['intent'],'key_message':s['key_message'],'layout_id':s['layout_id'],'source_block_ids':s['source_trace'],'chart_allowed':s['chart_allowed']} for i,s in enumerate(composition['slides'])],
 'native_chart_count':sum(1 for sl in prs.slides for sh in sl.shapes if sh.has_chart),
 'image_count':sum(1 for sl in prs.slides for sh in sl.shapes if sh.shape_type==13),
 'analysis':analysis,'layout_decisions':layout,'quality':quality,'asset_selection_benchmark':asset_selection,'data_visualization_recommendations':chart_recommendations,'click_only_policy':inspect_interaction_policy(out),
 'runtime_playback':'NOT_TESTED_IN_MICROSOFT_POWERPOINT','morph_runtime':'NOT_TESTED_IN_MICROSOFT_POWERPOINT','autoplay_policy':'click_only; no timed advancement; no embedded audio/video'}
with zipfile.ZipFile(out) as z:
 names=z.namelist(); slides=sorted(n for n in names if n.startswith('ppt/slides/slide') and n.endswith('.xml'))
 roots=[etree.fromstring(z.read(n)) for n in slides]
 report['xml_well_formed']=all(etree.fromstring(z.read(n)) is not None for n in slides)
 report['morph_transition_count']=sum(len(r.xpath('.//*[local-name()="morph"]')) for r in roots)
 report['animation_effect_count']=sum(len(r.xpath('.//*[local-name()="animEffect"]')) for r in roots)
 report['timed_advancement_parts']=[n for n,r in zip(slides,roots) if r.xpath('.//*[local-name()="transition"]/@advTm')]
report['sha256']=hashlib.sha256(out.read_bytes()).hexdigest()
(OUT/'STEP5_5_CONTENT_ANALYSIS_REPORT.json').write_text(json.dumps({'extraction':extracted,'analysis':content_inventory,'structured_data_integrity':{'source':structured_data,'chart_checks':data_integrity_checks},'asset_catalog':asset_catalog},ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'STEP5_5_STORYLINE_PLAN.json').write_text(json.dumps(storyline,ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'STEP5_5_SLIDE_DESIGN_AUDIT.json').write_text(json.dumps(report['slide_source_audit'],ensure_ascii=False,indent=2),encoding='utf-8')
with (OUT/'STEP5_5_SLIDE_DESIGN_AUDIT.csv').open('w',encoding='utf-8-sig',newline='') as f:
    import csv as _csv
    w=_csv.DictWriter(f,fieldnames=['slide_number','slide_id','role','intent','key_message','layout_id','source_block_ids','chart_allowed'])
    w.writeheader()
    for row in report['slide_source_audit']:
        row=dict(row); row['source_block_ids']='; '.join(row['source_block_ids']); w.writerow(row)
(OUT/'STEP5_5_VERIFICATION_REPORT.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k not in ('analysis','layout_decisions','quality')},ensure_ascii=False,indent=2))
