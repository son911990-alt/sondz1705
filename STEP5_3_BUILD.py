from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.oxml.ns import qn
from lxml import etree
import json, sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'src'))
from slideforge.pptx_builder.motion import apply_click_animation_sequence, apply_transition
from slideforge.pptx_builder.interaction import enforce_click_to_advance, inspect_interaction_policy
from slideforge.pptx_builder.assets import add_chart

OUT=ROOT/'output'; OUT.mkdir(exist_ok=True)
prs=Presentation(); prs.slide_width= Inches(13.333333); prs.slide_height= Inches(7.5); blank=prs.slide_layouts[6]
BG='071B25'; PANEL='102D38'; TEAL='56D6C2'; GOLD='F2B86B'; WHITE='F2F7F5'; MUTED='A8C0C4'; BLUE='68A8D8'

def shape(slide, name, kind, x,y,w,h, fill, line=None, transparency=0):
    sh=slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h)); sh.name=name
    sh.fill.solid(); sh.fill.fore_color.rgb=RGBColor.from_string(fill)
    if transparency: sh.fill.transparency=transparency
    if line:
        sh.line.color.rgb=RGBColor.from_string(line); sh.line.width=Pt(1.2)
    else: sh.line.fill.background()
    return sh

def text(slide,name,txt,x,y,w,h,size=18,color=WHITE,bold=False,align=None):
    sh=slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); sh.name=name
    tf=sh.text_frame; tf.clear(); tf.word_wrap=True
    p=tf.paragraphs[0]; p.text=txt
    if align is not None: p.alignment=align
    p.font.name='Aptos'; p.font.size=Pt(size); p.font.bold=bold; p.font.color.rgb=RGBColor.from_string(color)
    return sh

def base(title,kicker='SLIDEFORGE / VISUAL MOTION'):
    s=prs.slides.add_slide(blank); s.background.fill.solid(); s.background.fill.fore_color.rgb=RGBColor.from_string(BG)
    text(s,'!!global-kicker',kicker,.72,.35,8,.25,9,TEAL,True)
    text(s,'!!global-title',title,.72,.82,11.8,.72,28,WHITE,True)
    text(s,'!!global-footer','STEP 5.3  •  CLICK TO ADVANCE',.75,7.08,8,.18,8,MUTED,True)
    return s

def anim(s, specs):
    events=[]
    for sid,kind,effect,dur in specs: events.append({'shape_id':sid,'kind':kind,'effect':effect,'duration_ms':dur})
    return apply_click_animation_sequence(s,events,max_events=24)

def morph(s, pair='byObject'):
    # Morph transition is presenter-click triggered. Persistent object identity is encoded by !!shape names.
    return apply_transition(s,{'effect':'morph'},morph_eligible=True)

# 1. Opening image with click reveal.
s=prs.slides.add_slide(blank); s.background.fill.solid(); s.background.fill.fore_color.rgb=RGBColor.from_string(BG)
img=s.shapes.add_picture(str(ROOT/'assets/user_reference/ha_long_bay_cinematic.jpg'),0,0,prs.slide_width,prs.slide_height); img.name='!!hero-photo'
shape(s,'!!hero-rule',MSO_SHAPE.RECTANGLE,.95,1.2,.07,4.8,TEAL)
t1=text(s,'!!hero-title','VIỆT NAM\nQUA NHỮNG HÀNH TRÌNH',1.3,2.0,10,1.8,36,WHITE,True)
t2=text(s,'!!hero-subtitle','Một câu chuyện thị giác về khám phá và lựa chọn có trách nhiệm',1.35,4.15,8,.7,17,WHITE)
text(s,'!!hero-tag','A VISUAL STORY  /  2026',1.35,6.65,5,.25,10,GOLD,True)
anim(s,[(img.shape_id,'entrance','fade',700),
         (s.shapes[1].shape_id,'entrance','wipe',420),
         (t1.shape_id,'entrance','fade',650),(t2.shape_id,'entrance','fly_in',550),
         (s.shapes[4].shape_id,'entrance','fade',400)])

# 2. Staged introduction.
s=base('Mọi hành trình đều để lại dấu chân','01 / INTRODUCTION')
lead=text(s,'!!intro-lead','Điều ta nhìn thấy chỉ là một phần câu chuyện.',.95,2.0,10.8,.75,25,WHITE,True)
for i,(a,b) in enumerate([('KHÁM PHÁ','Đi để hiểu một vùng đất.'),('TÔN TRỌNG','Giữ gìn điều làm nơi ấy khác biệt.'),('TRÁCH NHIỆM','Để dấu chân nhẹ hơn giá trị nhận lại.')]):
    x=.95+i*4.12
    card=shape(s,f'!!intro-card-{i}',MSO_SHAPE.ROUNDED_RECTANGLE,x,3.35,3.55,2.1,PANEL,'28515A')
    n=text(s,f'!!intro-num-{i}',f'0{i+1}',x+.25,3.62,.7,.4,20,TEAL,True)
    h=text(s,f'!!intro-head-{i}',a,x+.25,4.18,3,.35,14,GOLD,True)
    d=text(s,f'!!intro-desc-{i}',b,x+.25,4.68,3,.55,12,WHITE)
anim(s,[(lead.shape_id,'entrance','fade',500),
         (s.shapes[4].shape_id,'entrance','fly_in',420)] +
         [(sh.shape_id,'entrance','fly_in',420) for sh in list(s.shapes)[5:]])

# 3-4 Morph pair 1: hero photograph travels from editorial crop to large cinematic image; title moves.
s=base('Một vùng vịnh, nhiều góc nhìn','02 / MORPH PAIR 01 • PHOTO + TITLE')
p=s.shapes.add_picture(str(ROOT/'assets/user_reference/ha_long_bay_cinematic.jpg'), Inches(1), Inches(2.0), Inches(5.3), Inches(3.9)); p.name='!!morph-ha-long-photo'
cap=text(s,'!!morph-ha-long-caption','VỊNH HẠ LONG',7.0,2.45,4.8,.6,25,GOLD,True)
note=text(s,'!!morph-ha-long-note','Từ một khung ảnh tư liệu đến toàn cảnh mở rộng.',7.0,3.3,4.6,1.0,17,WHITE)
anim(s,[(p.shape_id,'entrance','zoom',650),(cap.shape_id,'entrance','fade',420),(note.shape_id,'entrance','fade',420)])

s=base('Không gian mở ra từ cùng một điểm nhìn','02 / MORPH PAIR 01 • CONTINUATION')
p=s.shapes.add_picture(str(ROOT/'assets/user_reference/ha_long_bay_cinematic.jpg'), Inches(.25), Inches(1.6), Inches(12.8), Inches(5.2)); p.name='!!morph-ha-long-photo'
text(s,'!!morph-ha-long-caption','VỊNH HẠ LONG',.9,1.95,5,.65,27,GOLD,True)
text(s,'!!morph-ha-long-note','Khung ảnh mở rộng, tiêu đề đổi vị trí và tỷ lệ để dẫn mắt vào cảnh quan.',.95,5.95,9,.5,14,WHITE)
morph(s)

# 5-6 Morph pair 2: infographic nodes reflow around a central hub.
s=base('Một hành trình có trách nhiệm gồm những gì?','03 / MORPH PAIR 02 • INFOGRAPHIC')
hub=shape(s,'!!infographic-hub',MSO_SHAPE.OVAL,5.55,2.55,2.1,2.1,TEAL)
hub_label=text(s,'!!infographic-hub-label','HÀNH\nTRÌNH',5.87,3.08,1.5,.8,17,BG,True,PP_ALIGN.CENTER)
coords=[(.95,2.1),(9.75,2.1),(.95,4.85),(9.75,4.85)]
labels=[('TÌM HIỂU','Văn hóa và bối cảnh'),('TÔN TRỌNG','Con người và thiên nhiên'),('GIẢM TÁC ĐỘNG','Rác thải và tài nguyên'),('LAN TỎA','Giá trị tích cực')]
for i,((x,y),(a,b)) in enumerate(zip(coords,labels)):
    node=shape(s,f'!!infographic-node-{i}',MSO_SHAPE.ROUNDED_RECTANGLE,x,y,2.7,1.15,PANEL,'35616A')
    head=text(s,f'!!infographic-head-{i}',a,x+.18,y+.18,2.3,.3,13,GOLD,True)
    body=text(s,f'!!infographic-body-{i}',b,x+.18,y+.58,2.35,.35,10,WHITE)
    if i==0: infographic_events=[(hub.shape_id,'entrance','zoom',500),(hub_label.shape_id,'entrance','fade',350)]
    infographic_events.extend([(node.shape_id,'entrance','fly_in',430),(head.shape_id,'entrance','fade',300),(body.shape_id,'entrance','fade',300)])
anim(s,infographic_events)

s=base('Bốn lựa chọn cùng hội tụ','03 / MORPH PAIR 02 • RE-FLOW')
shape(s,'!!infographic-hub',MSO_SHAPE.OVAL,5.75,2.7,1.75,1.75,GOLD)
text(s,'!!infographic-hub-label','GIÁ TRỊ\nCHUNG',5.94,3.12,1.4,.7,14,BG,True,PP_ALIGN.CENTER)
coords2=[(1.1,1.9),(9.55,1.9),(1.1,5.0),(9.55,5.0)]
for i,((x,y),(a,b)) in enumerate(zip(coords2,labels)):
    shape(s,f'!!infographic-node-{i}',MSO_SHAPE.ROUNDED_RECTANGLE,x,y,2.95,1.0,TEAL if i%2==0 else PANEL,'35616A')
    text(s,f'!!infographic-head-{i}',a,x+.18,y+.14,2.55,.28,12,BG if i%2==0 else GOLD,True)
    text(s,f'!!infographic-body-{i}',b,x+.18,y+.52,2.55,.3,10,BG if i%2==0 else WHITE)
morph(s)

# 7-8 Morph pair 3: chart columns scale and move; data chart stays editable as native shapes.
s=base('Từ dữ liệu đến quyết định','04 / MORPH PAIR 03 • DATA STORY')
chart_sub=text(s,'!!chart-subtitle','MINH HỌA MỨC ĐỘ ƯU TIÊN',1,1.8,6,.3,11,TEAL,True)
vals=[2.0,3.0,4.0,2.6]
chart_events=[(chart_sub.shape_id,'entrance','fade',350)]
for i,v in enumerate(vals):
    x=1.25+i*1.65
    bar=shape(s,f'!!chart-bar-{i}',MSO_SHAPE.RECTANGLE,x,5.7-v,.8,v,BLUE if i<3 else GOLD)
    label=text(s,f'!!chart-label-{i}', ['TÌM HIỂU','TÔN TRỌNG','GIẢM TÁC ĐỘNG','LAN TỎA'][i],x-.25,5.9,1.35,.5,9,WHITE,True,PP_ALIGN.CENTER)
    chart_events.extend([(bar.shape_id,'entrance','wipe',420),(label.shape_id,'entrance','fade',280)])
insight=text(s,'!!chart-insight','Các ưu tiên cần được nhìn cùng nhau, không tách rời.',8.3,2.65,3.7,1.2,19,WHITE,True)
chart_events.append((insight.shape_id,'entrance','fade',420))
anim(s,chart_events)

s=base('Cùng dữ liệu, một cách đọc khác','04 / MORPH PAIR 03 • FOCUS')
text(s,'!!chart-subtitle','MINH HỌA MỨC ĐỘ ƯU TIÊN',.9,1.7,6,.3,11,TEAL,True)
for i,v in enumerate([2.0,3.0,4.0,2.6]):
    x=2.1+i*2.1; h=v*1.05
    shape(s,f'!!chart-bar-{i}',MSO_SHAPE.RECTANGLE,x,5.65-h,1.05,h,GOLD if i==2 else BLUE)
    text(s,f'!!chart-label-{i}', ['TÌM HIỂU','TÔN TRỌNG','GIẢM TÁC ĐỘNG','LAN TỎA'][i],x-.25,5.9,1.6,.45,10,WHITE,True,PP_ALIGN.CENTER)
text(s,'!!chart-insight','Điểm nhấn chuyển sang giảm tác động: một quyết định cụ thể tạo khác biệt.',.95,6.45,11,.4,13,GOLD,True)
morph(s)

# 9. Large photo reveal.
s=base('Cảnh quan không chỉ để ngắm','05 / IMAGE REVEAL')
photo=s.shapes.add_picture(str(ROOT/'assets/user_reference/cultural_gathering.png'), Inches(.9), Inches(1.75), Inches(11.5), Inches(4.8)); photo.name='!!culture-photo'
cap=text(s,'!!culture-caption','Tôn trọng nhịp sống và bản sắc địa phương.',1.05,6.6,9,.35,14,GOLD,True)
anim(s,[(photo.shape_id,'entrance','zoom',700),(cap.shape_id,'entrance','fade',450)])

# 10. Photo transition to a different editorial composition, same persistent image identity.
s=base('Từ quan sát đến thấu hiểu','05 / IMAGE MORPH CONTINUATION')
photo=s.shapes.add_picture(str(ROOT/'assets/user_reference/cultural_gathering.png'), Inches(6.25), Inches(1.65), Inches(6.2), Inches(4.95)); photo.name='!!culture-photo'
text(s,'!!culture-caption','BẢN SẮC ĐỊA PHƯƠNG',.95,2.25,4.7,.5,21,GOLD,True)
text(s,'!!culture-note','Một trải nghiệm có ý nghĩa bắt đầu bằng sự quan sát và tôn trọng.',.95,3.05,4.7,1.2,17,WHITE)
morph(s)

# 11. Closing narrative, staged infographic.
s=base('Ba lựa chọn nhỏ tạo nên khác biệt','06 / TAKEAWAYS')
for i,(a,b) in enumerate([('TÌM HIỂU','Trước khi đánh giá.'),('TÔN TRỌNG','Trước khi trải nghiệm.'),('GIỮ GÌN','Để hành trình còn tiếp nối.')]):
    x=1.0+i*4.1
    c=shape(s,f'!!takeaway-{i}',MSO_SHAPE.OVAL,x,2.5,1.15,1.15,TEAL if i==0 else PANEL,'35616A')
    text(s,f'!!takeaway-number-{i}',f'0{i+1}',x+.28,2.85,.6,.3,18,BG if i==0 else GOLD,True,PP_ALIGN.CENTER)
    text(s,f'!!takeaway-head-{i}',a,x,4.0,3.2,.4,17,WHITE,True)
    text(s,f'!!takeaway-body-{i}',b,x,4.55,3.4,.5,13,MUTED)
anim(s,[(sh.shape_id,'entrance','fade',430) for sh in list(s.shapes)[3:]])

# 12. Intentional closing visual.
s=prs.slides.add_slide(blank); s.background.fill.solid(); s.background.fill.fore_color.rgb=RGBColor.from_string(BG)
photo=s.shapes.add_picture(str(ROOT/'assets/user_reference/ha_long_bay_cinematic.jpg'),0,0,prs.slide_width,prs.slide_height); photo.name='!!closing-photo'
kicker=text(s,'!!closing-kicker','THE JOURNEY CONTINUES',1.0,1.55,7,.3,11,TEAL,True)
end=text(s,'!!closing-title','ĐI XA HƠN.\nĐỂ LẠI ÍT HƠN.',1.0,2.25,9,1.65,36,WHITE,True)
line=text(s,'!!closing-line','CẢM ƠN ĐÃ ĐỒNG HÀNH',1.05,5.75,6,.35,12,GOLD,True)
anim(s,[(photo.shape_id,'entrance','fade',700),(kicker.shape_id,'entrance','fade',380),
         (end.shape_id,'entrance','fade',650),(line.shape_id,'entrance','wipe',420)])

# All slides remain manual advance; Morph transitions themselves are click-triggered.
policy=enforce_click_to_advance(prs)
out=OUT/'SLIDEFORGE_STEP5_3_VISUAL_MOTION_TRUE_MORPH_DEMO.pptx'; prs.save(out)
# Structural inspection
with __import__('zipfile').ZipFile(out) as z:
    slides=sorted([n for n in z.namelist() if n.startswith('ppt/slides/slide') and n.endswith('.xml')])
    roots=[etree.fromstring(z.read(n)) for n in slides]
    morph_count=sum(len(r.xpath('.//*[local-name()="morph"]')) for r in roots)
    anim_count=sum(len(r.xpath('.//*[local-name()="animEffect"]')) for r in roots)
    tagged={}
    for i,r in enumerate(roots,1):
        for nm in r.xpath('.//*[local-name()="cNvPr"]/@name'):
            if nm.startswith('!!'): tagged.setdefault(nm,[]).append(i)
    pairs={k:v for k,v in tagged.items() if len(set(v))>1}
    no_adv=[n for n,r in zip(slides,roots) if r.xpath('.//*[local-name()="transition"]/@advTm')]
    xml_ok=True
    for r in roots: etree.fromstring(etree.tostring(r))
report={'pptx':str(out),'slide_count':len(prs.slides),'morph_transition_count':morph_count,'click_animation_effect_count':anim_count,
        'persistent_morph_identities':{k:v for k,v in pairs.items()},'morph_identity_count':len(pairs),'xml_parse_ok':xml_ok,
        'timed_advancement_parts':no_adv,'interaction_policy':inspect_interaction_policy(out),
        'editable_shapes':sum(len(s.shapes) for s in prs.slides),'runtime_playback':'NOT_TESTED_IN_MICROSOFT_POWERPOINT',
        'notes':'Morph XML and persistent !! object names are structural evidence only; actual interpolation requires Microsoft PowerPoint playback.'}
(OUT/'STEP5_3_STRUCTURAL_VERIFICATION.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2))
