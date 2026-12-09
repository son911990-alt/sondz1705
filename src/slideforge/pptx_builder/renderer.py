"""Premium 16:9 slide renderer. All text, shapes, charts and tables remain editable."""
from __future__ import annotations
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.chart import XL_CHART_TYPE
from pptx.oxml.xmlchemy import OxmlElement
from pptx.oxml.ns import qn
from PIL import Image
from .assets import add_image, add_chart, add_table
from .motion import apply_transition, apply_simple_entrance, apply_click_animation_sequence
from .interaction import enforce_click_to_advance
from slideforge.visual_design import VisualDesignEngine

W, H = 13.333333, 7.5

def _hex(v, default='071A22'):
    v=str(v or default).replace('#','').upper(); return v if len(v)==6 else default

def _rgb(v): return RGBColor.from_string(_hex(v))

def _shape(slide, kind, x,y,w,h, fill, line=None, radius=False, transparency=0):
    types={'rect':MSO_SHAPE.RECTANGLE,'round':MSO_SHAPE.ROUNDED_RECTANGLE,'ellipse':MSO_SHAPE.OVAL,'line':MSO_SHAPE.RECTANGLE,'arc':MSO_SHAPE.ARC}
    shp=slide.shapes.add_shape(types.get(kind,MSO_SHAPE.RECTANGLE), Inches(x), Inches(y), Inches(w), Inches(h))
    if fill:
        shp.fill.solid(); shp.fill.fore_color.rgb=_rgb(fill)
        if transparency:
            try: shp.fill.transparency=transparency
            except Exception: pass
    else: shp.fill.background()
    if line: shp.line.color.rgb=_rgb(line); shp.line.width=Pt(1)
    else: shp.line.fill.background()
    if kind=='round':
        try: shp.adjustments[0]=.08
        except Exception: pass
    return shp

def _line(slide,x1,y1,x2,y2,color,width=1.4):
    s=slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    s.line.color.rgb=_rgb(color); s.line.width=Pt(width); return s

def _text(slide, text, x,y,w,h, size=16, color='F3F5F0', bold=False, font='Inter', align=None, valign=MSO_ANCHOR.TOP, margin=.02, italic=False, tracking=None):
    box=slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); tf=box.text_frame
    tf.clear(); tf.word_wrap=True; tf.margin_left=tf.margin_right=Inches(margin); tf.margin_top=tf.margin_bottom=Inches(margin); tf.vertical_anchor=valign
    for i,line in enumerate(str(text or '').split('\n')):
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph(); p.text=line; p.space_after=Pt(4)
        if align is not None: p.alignment=align
        for r in p.runs:
            r.font.name=font; r.font.size=Pt(size); r.font.bold=bold; r.font.italic=italic; r.font.color.rgb=_rgb(color)
            if tracking is not None:
                try: r._r.get_or_add_rPr().set('spc',str(tracking))
                except Exception: pass
    return box

def _image(slide,path,x,y,w,h,focus=(.5,.5),line=None):
    p=Path(path)
    if not p.is_file(): raise FileNotFoundError(f'Image asset not found: {p}')
    pic=slide.shapes.add_picture(str(p), Inches(x), Inches(y), width=Inches(w), height=Inches(h))
    with Image.open(p) as im:
        iw,ih=im.size; target=w/h; ratio=iw/ih
        if ratio>target:
            visible=target/ratio; left=max(0,min(1-visible,focus[0]-visible/2)); pic.crop_left=left; pic.crop_right=1-left-visible
        else:
            visible=ratio/target; top=max(0,min(1-visible,focus[1]-visible/2)); pic.crop_top=top; pic.crop_bottom=1-top-visible
    if line:
        frame=_shape(slide,'round',x,y,w,h,None,line); frame.fill.background()
    return pic

def _bg(slide,t):
    slide.background.fill.solid(); slide.background.fill.fore_color.rgb=_rgb(t.background)
    # Subtle editorial rails and quiet corner geometry.
    _shape(slide,'rect',.55,.42,.035,6.55,t.accent_2)
    _shape(slide,'ellipse',12.15,.18,.78,.78,None,t.line)

def _kicker(slide,text,t,x=.9,y=.45): _text(slide,str(text).upper(),x,y,11.5,.22,t.kicker_size,t.accent_2,True,t.body_font,tracking=90)

def _title(slide,title,kicker,t,number,total):
    _kicker(slide,kicker,t)
    tb=_text(slide,title,.9,.88,11.5,.78,VisualDesignEngine.typography({'title':title}),t.ink,True,t.title_font)
    tb.name='!!deck-title'
    _line(slide,.9,1.78,1.62,1.78,t.accent,2.3)
    _text(slide,f'{number:02d}  /  {total:02d}',11.65,7.20,.85,.22,10,t.muted,True,t.body_font,PP_ALIGN.RIGHT)

def _footer(slide,topic,t):
    _text(slide,topic.upper(),.9,7.20,7,.22,10,t.muted,True,t.body_font,tracking=40)

def _body(slide,text,x,y,w,h,t,size=16,bold=False):
    words=len(str(text or '').split()); lines=max(1,int(words*0.58/max(1,w*5.0)))
    if lines>5: size=max(12,size-3)
    if lines>8: size=max(11,size-2)
    return _text(slide,text,x,y,w,h,size,t.ink,bold,t.body_font)

def _pill(slide,text,x,y,w,t,fill=None,color=None):
    _shape(slide,'round',x,y,w,.34,fill or t.surface_2)
    _text(slide,text.upper(),x+.12,y+.07,w-.24,.22,9,color or t.accent_2,True,t.body_font,align=PP_ALIGN.CENTER,tracking=35,margin=0)

def _number(slide,n,x,y,t,size=40): _text(slide,n,x,y,1.4,max(.62,size*1.35/72),size,t.accent,True,t.title_font)

def _cards(slide,items,t,x=.9,y=2.15,w=11.55,h=4.25,columns=3):
    items=(items or [{'label':'CONTENT SLOT','title':'Nội dung chưa cung cấp','detail':'Bổ sung nội dung nguồn để hoàn thiện slide.'}])[:6]; gap=.18; rows=(len(items)+columns-1)//columns; cw=(w-gap*(columns-1))/columns; ch=(h-gap*(rows-1))/rows
    for i,item in enumerate(items):
        xx=x+(i%columns)*(cw+gap); yy=y+(i//columns)*(ch+gap)
        label=item.get('label',f'0{i+1}') if isinstance(item,dict) else f'0{i+1}'
        head=item.get('title',str(item)) if isinstance(item,dict) else str(item)
        detail=item.get('detail','') if isinstance(item,dict) else ''
        _shape(slide,'round',xx,yy,cw,ch,t.surface,line=t.line)
        _shape(slide,'rect',xx+.22,yy+.24,.045,.52,t.accent_2)
        _text(slide,str(label).upper(),xx+.4,yy+.27,cw-.65,.2,9,t.accent,True,t.body_font,tracking=55)
        _text(slide,head,xx+.25,yy+.9,cw-.5,.65,19,t.ink,True,t.title_font)
        if detail: _text(slide,detail,xx+.25,yy+1.68,cw-.5,max(.45,ch-1.85),12,t.muted,False,t.body_font)

def _timeline(slide,items,t):
    n=min(5,len(items)); x0=1.65; span=9.9; yy=4.0
    _line(slide,x0,yy,x0+span,yy,t.line,3)
    for i,it in enumerate(items[:n]):
        xx=x0+i*span/max(1,n-1); title=it.get('title',str(it)) if isinstance(it,dict) else str(it); detail=it.get('detail','') if isinstance(it,dict) else ''
        _shape(slide,'ellipse',xx-.11,yy-.11,.22,.22,t.accent_2)
        up=i%2==0; ty=2.35 if up else 4.45
        _line(slide,xx,yy-.12 if up else yy+.12,xx,ty+.55 if up else ty-.15,t.line,1.2)
        _text(slide,f'{i+1:02d}',xx-.3,ty-.28,.6,.2,9,t.accent,True,t.body_font,align=PP_ALIGN.CENTER)
        _text(slide,title,xx-.82,ty,1.64,.55,14,t.ink,True,t.title_font,align=PP_ALIGN.CENTER)
        if detail: _text(slide,detail,xx-.88,ty+.62,1.76,.75,10,t.muted,False,t.body_font,align=PP_ALIGN.CENTER)

def _process(slide,items,t):
    items=items or ['Bước 1','Bước 2','Bước 3','Kết quả']; n=min(5,len(items)); gap=.18; x=.92; y=2.75; w=11.45; cw=(w-gap*(n-1))/n
    for i,it in enumerate(items[:n]):
        xx=x+i*(cw+gap); head=it.get('title',str(it)) if isinstance(it,dict) else str(it); detail=it.get('detail','') if isinstance(it,dict) else ''
        _shape(slide,'round',xx,y,cw,2.8,t.surface,line=t.line)
        _number(slide,f'{i+1:02d}',xx+.2,y+.25,t,31)
        _text(slide,head,xx+.2,y+1.05,cw-.4,.55,15,t.ink,True,t.title_font)
        if detail: _text(slide,detail,xx+.2,y+1.72,cw-.4,.7,10,t.muted,False,t.body_font)
        if i<n-1:
            _line(slide,xx+cw,y+1.38,xx+cw+gap,y+1.38,t.accent_2,2)

def _comparison(slide,items,t):
    for i,it in enumerate(items[:2]):
        x=.95+i*5.85; title=it.get('title',f'Option {i+1}'); points=it.get('points',[]); tone=t.accent_2 if i==0 else t.accent
        _shape(slide,'round',x,2.2,5.45,4.15,t.surface,line=t.line)
        _shape(slide,'rect',x+.28,2.5,.06,.55,tone)
        _text(slide,title,x+.52,2.48,4.5,.48,21,t.ink,True,t.title_font)
        for j,p in enumerate(points[:4]):
            _shape(slide,'ellipse',x+.52,3.35+j*.62,.12,.12,tone)
            _text(slide,p,x+.8,3.28+j*.62,4.15,.42,12,t.muted,False,t.body_font)

def _photo_panel(slide,path,t,x=.9,y=2.15,w=7.4,h=4.45,focus=(.5,.5)):
    _image(slide,path,x,y,w,h,focus)
    _shape(slide,'rect',x,y+h-.75,w,.75,t.background,transparency=20)

def _render_slide(slide,s,lid,idx,total,plan,t,engine):
    topic=plan.get('project_metadata',{}).get('topic','SLIDEFORGE')
    title=s.get('title',''); body=s.get('text') or s.get('content_summary') or ''
    assets=plan.get('asset_library',{})
    image_path=s.get('image_path')
    if image_path and not Path(image_path).is_absolute(): image_path=str(Path(plan.get('_base_dir','.') )/image_path)
    if not image_path:
        image_path=assets.get(s.get('image_asset',''))
        if image_path and not Path(image_path).is_absolute(): image_path=str(Path(plan.get('_base_dir','.'))/image_path)
    _bg(slide,t)
    if lid=='L-01':
        # Cinematic opening with full-bleed source photograph and editorial type.
        if image_path and Path(image_path).exists(): _image(slide,image_path,0,0,W,H,focus=(.48,.48))
        else: _shape(slide,'rect',0,0,W,H,t.surface)
        # A restrained opaque panel separates the headline from the busy illustration.
        title_panel=_shape(slide,'round',.88,1.62,7.15,3.55,t.background,line=t.line)
        title_panel.name='!!title-backplate'
        _shape(slide,'rect',.88,1.62,.055,3.55,t.accent)
        _kicker(slide,s.get('eyebrow','A VISUAL JOURNEY'),t,1.2,1.92)
        tb=_text(slide,title,1.2,2.38,6.35,1.25,34,'FFFFFF',True,t.title_font); tb.name='!!deck-title'
        _text(slide,body,1.22,3.92,6.25,.72,16,'E5EFEB',False,t.body_font)
        _pill(slide,s.get('tag','FIELD NOTES / VIETNAM'),1.22,4.72,2.5,t,fill=t.surface,color='FFFFFF')
    elif lid=='L-02':
        _title(slide,title,s.get('eyebrow','THE IDEA'),t,idx,total)
        _body(slide,body,.95,2.2,4.55,2.6,t,19)
        _text(slide,s.get('pull_quote','Một hành trình đáng nhớ bắt đầu từ cách ta nhìn nơi mình đến.'),.95,5.0,4.45,.95,14,t.accent,True,t.title_font)
        if image_path and Path(image_path).exists(): _image(slide,image_path,6.0,2.15,6.25,4.3,focus=(.52,.5))
        else:
            _shape(slide,'round',6.0,2.15,6.25,4.3,t.surface,line=t.line)
            _number(slide,'01',6.5,2.8,t,64); _text(slide,s.get('visual_label','SEE THE PLACE'),6.55,4.0,4.8,.4,18,t.ink,True,t.title_font)
    elif lid=='L-03':
        _title(slide,title,s.get('eyebrow','THE EXPERIENCE'),t,idx,total)
        _cards(slide,s.get('cards',[]),t,columns=3)
    elif lid=='L-04':
        _title(slide,title,s.get('eyebrow','A DAY IN MOTION'),t,idx,total)
        _timeline(slide,s.get('timeline',[]),t)
        _text(slide,s.get('note','Lịch trình minh họa, có thể thay đổi theo điểm đến.'),.95,6.45,10.7,.3,10,t.muted,False,t.body_font)
    elif lid=='L-05':
        _title(slide,title,s.get('eyebrow','THE BIG PICTURE'),t,idx,total)
        nodes=s.get('nodes',[]); cx,cy=6.65,4.15
        coords=[(2.35,3.0),(5.0,2.35),(8.5,2.35),(10.7,3.55),(8.9,5.5),(4.1,5.5)]
        for i,node in enumerate(nodes[:6]):
            x,y=coords[i]; _line(slide,cx,cy,x+1.075,y+.45,t.line,1.8)
        _shape(slide,'ellipse',cx-.9,cy-.9,1.8,1.8,t.surface_2,line=t.accent_2)
        _text(slide,s.get('center_label','TRẢI NGHIỆM'),cx-.75,cy-.22,1.5,.52,12,t.ink,True,t.title_font,align=PP_ALIGN.CENTER)
        for i,node in enumerate(nodes[:6]):
            x,y=coords[i]
            _shape(slide,'round',x,y,2.15,.9,t.surface,line=t.line)
            _text(slide,node.get('title',str(node)) if isinstance(node,dict) else str(node),x+.12,y+.18,1.9,.5,12,t.ink,True,t.body_font,align=PP_ALIGN.CENTER)
    elif lid=='L-06':
        _title(slide,title,s.get('eyebrow','ILLUSTRATIVE DATA'),t,idx,total)
        if s.get('chart'):
            if s.get('secondary_chart'):
                _text(slide,s.get('chart_heading','LƯỢT KHÁCH THEO NĂM'),.95,1.92,5.65,.28,10,t.accent_2,True,t.body_font)
                _text(slide,s.get('secondary_chart_heading','THỊ TRƯỜNG GỬI KHÁCH'),6.85,1.92,5.5,.28,10,t.accent_2,True,t.body_font)
                add_chart(slide,s['chart'], Inches(.8), Inches(2.25), Inches(5.65), Inches(4.05), [t.accent_2,t.accent])
                add_chart(slide,s['secondary_chart'], Inches(6.75), Inches(2.25), Inches(5.7), Inches(4.05), [t.accent,t.accent_2])
                _text(slide,s.get('chart_note','Dữ liệu minh họa, không phải thống kê thực tế.'),1.05,6.55,10.8,.25,9,t.muted,False,t.body_font)
            else:
                add_chart(slide,s['chart'], Inches(1.0), Inches(2.15), Inches(8.0), Inches(4.35), [t.accent_2,t.accent])
                _shape(slide,'round',9.45,2.45,2.7,3.55,t.surface,line=t.line)
                _text(slide,s.get('insight_label','KEY TAKEAWAY'),9.72,2.78,2.1,.25,9,t.accent,True,t.body_font)
                _text(slide,s.get('insight','Đọc xu hướng trước khi đọc từng con số.'),9.72,3.35,2.05,1.55,17,t.ink,True,t.title_font)
                _text(slide,s.get('chart_note','Dữ liệu minh họa, không phải thống kê thực tế.'),1.05,6.55,10.8,.25,9,t.muted,False,t.body_font)
        else: _cards(slide,s.get('cards',[]),t)
    elif lid=='L-07':
        _kicker(slide,s.get('eyebrow','A MOMENT, HELD'),t)
        headline=_text(slide,title,.9,.85,11.5,.65,28,t.ink,True,t.title_font); headline.name='!!deck-title'
        if image_path and Path(image_path).exists(): _image(slide,image_path,.9,1.75,11.45,4.8,focus=(.5,.48))
        _text(slide,s.get('caption',body),.95,6.48,11.0,.48,10,t.muted,False,t.body_font,italic=True)
        _text(slide,f'{idx:02d} / {total:02d}',11.65,7.02,.85,.24,10,t.muted,True,t.body_font,PP_ALIGN.RIGHT)
    elif lid=='L-08':
        _title(slide,title,s.get('eyebrow','TWO WAYS TO TRAVEL'),t,idx,total)
        _comparison(slide,s.get('comparison',[]),t)
        if s.get('conclusion'): _text(slide,s['conclusion'],1.0,6.55,11.2,.3,12,t.accent,True,t.body_font)
    elif lid=='L-09':
        _shape(slide,'rect',0,0,W,H,t.surface)
        _kicker(slide,s.get('eyebrow','A THOUGHT TO KEEP'),t,1.0,1.0)
        _text(slide,'“',.9,1.5,1.3,1.65,76,t.accent,True,t.title_font)
        quote_box=_text(slide,s.get('quote',body),1.5,2.1,10.1,2.25,31,t.ink,True,t.title_font); quote_box.name='!!deck-title'
        _line(slide,1.55,5.25,2.35,5.25,t.accent,2)
        _text(slide,s.get('attribution','GHI NHỚ TRÊN MỌI HÀNH TRÌNH'),1.55,5.55,8,.3,10,t.muted,True,t.body_font,tracking=60)
        _text(slide,f'{idx:02d} / {total:02d}',11.65,7.02,.85,.24,10,t.muted,True,t.body_font,PP_ALIGN.RIGHT)
    elif lid=='L-10':
        if image_path and Path(image_path).exists(): _image(slide,image_path,7.0,0,6.33,H,focus=(.55,.5))
        _shape(slide,'rect',0,0,7.45,H,t.background)
        _kicker(slide,s.get('eyebrow','CHAPTER TWO'),t,1.0,1.15)
        chapter_title=_text(slide,title,1.0,2.05,5.7,1.75,36,t.ink,True,t.title_font); chapter_title.name='!!deck-title'
        _text(slide,body,1.02,4.35,5.35,1.1,15,t.muted,False,t.body_font)
        _text(slide,f'{idx:02d} / {total:02d}',1.0,6.92,.9,.24,9,t.muted,True,t.body_font)
    elif lid=='L-11':
        _title(slide,title,s.get('eyebrow','FROM INTENTION TO ACTION'),t,idx,total)
        _process(slide,s.get('steps',[]),t)
        _text(slide,s.get('note','Bắt đầu từ lựa chọn nhỏ, lặp lại một cách có ý thức.'),1.0,6.15,10.5,.35,11,t.muted,False,t.body_font)
    elif lid=='L-12':
        if image_path and Path(image_path).exists(): _image(slide,image_path,0,0,W,H,focus=(.5,.5))
        else:
            _shape(slide,'rect',0,0,W,H,t.background)
        _shape(slide,'rect',.9,1.0,.055,5.2,t.accent)
        _shape(slide,'ellipse',9.8,1.25,2.25,2.25,None,t.line)
        _shape(slide,'ellipse',10.25,1.7,1.35,1.35,None,t.accent_2)
        _text(slide,f'{idx:02d}',10.55,2.12,.8,.35,17,t.ink,True,t.title_font,align=PP_ALIGN.CENTER)
        _kicker(slide,s.get('eyebrow','THE LASTING IMPRESSION'),t,1.15,1.1)
        closing_title=_text(slide,title,1.15,1.72,8.2,1.3,34,'FFFFFF',True,t.title_font); closing_title.name='!!deck-title'
        _text(slide,body,1.18,3.35,7.9,.9,17,'E5EFEB',False,t.body_font)
        points=s.get('takeaways',[])
        for i,p in enumerate(points[:3]):
            yy=4.55+i*.5; _shape(slide,'ellipse',1.2,yy+.07,.12,.12,t.accent)
            _text(slide,p,1.48,yy,7.6,.32,13,'F2F5F1',True,t.body_font)
        _line(slide,1.18,6.25,3.0,6.25,t.accent,1.8)
        _text(slide,'THANK YOU  ·  KEEP THE EVIDENCE CLOSE',1.18,6.48,7,.25,10,t.accent,True,t.body_font,tracking=60)
        _text(slide,f'{idx:02d} / {total:02d}',11.65,7.20,.85,.22,10,'E6ECE8',True,t.body_font,PP_ALIGN.RIGHT)
    else:
        _title(slide,title,s.get('eyebrow','FIELD NOTE'),t,idx,total); _body(slide,body,1,2.2,11,3.8,t,18)
    # Stable title identity is retained across scenes for authored continuity.
    _footer(slide,topic,t)
    return {'slide':idx,'layout_id':lid,'title_chars':len(title),'body_words':len(str(body).split()),'image_used':bool(image_path and Path(image_path).exists()),'density':engine.layout_density(s)}

def render_plan(plan: dict, output_path: str|Path) -> dict:
    if plan.get('plan_type')!='SLIDEFORGE Unified Design Plan': raise ValueError('Unsupported Unified Design Plan')
    slides=plan.get('slide_structure') or []
    if not slides: raise ValueError('Unified Design Plan has no slide_structure')
    prs=Presentation(); prs.slide_width=Inches(W); prs.slide_height=Inches(H); blank=prs.slide_layouts[6]
    topic=plan.get('project_metadata',{}).get('topic','SLIDEFORGE')
    style=plan.get('design_brief',{}).get('design_decision',{}).get('primary_style',{}).get('style_id')
    tokens=VisualDesignEngine().choose_theme(topic,style,plan.get('visual_theme'))
    engine=VisualDesignEngine(); layout_map={x['slide_number']:x for x in plan.get('layout_map',{}).get('slide_layout_map',[])}
    motion_slides={x.get('source',{}).get('slide_number',i):x for i,x in enumerate(plan.get('motion_map',{}).get('slides',[]),1)}
    report=[]; motion_report=[]
    for idx,s in enumerate(slides,1):
        slide=prs.slides.add_slide(blank); lid=layout_map.get(idx,{}).get('layout_id',s.get('layout_id','L-02'))
        report.append(_render_slide(slide,s,lid,idx,len(slides),plan,tokens,engine))
        motion=motion_slides.get(idx,{})
        incoming=motion.get('incoming_transition') or motion.get('transition') or {}
        if isinstance(incoming,str): incoming={'type':incoming}
        morph_eligible=bool(motion.get('morph',{}).get('eligible') and motion.get('morph',{}).get('object_transforms'))
        animation_events=[]
        shape_by_name={sh.name:sh for sh in slide.shapes}
        text_targets=[sh for sh in slide.shapes if getattr(sh,'has_text_frame',False) and sh.text_frame.text.strip()]
        for event in motion.get('animations',{}).get('events',[]):
            object_id=str(event.get('object_id',''))
            target=shape_by_name.get(object_id) or (text_targets[min(len(animation_events),len(text_targets)-1)] if text_targets else None)
            if target is None: continue
            kind=str(event.get('kind','entrance')).lower()
            effect=str(event.get('effect','fade')).lower()
            if effect not in {'fade','fly_in','wipe','zoom','flash','teeter','grow_shrink'}:
                effect='fade'
            animation_events.append({'shape_id':target.shape_id,'kind':kind,'effect':effect,
                                     'duration_ms':int(float(event.get('duration_seconds',.42))*1000)})
        animation_result=apply_click_animation_sequence(slide,animation_events) if animation_events else apply_simple_entrance(slide,enabled=False)
        motion_report.append({'slide_number':idx,**apply_transition(slide,incoming,morph_eligible=morph_eligible),
                              'animation':animation_result})
    interaction_policy=enforce_click_to_advance(prs)
    out=Path(output_path); out.parent.mkdir(parents=True,exist_ok=True); prs.save(out)
    return {'pptx_path':str(out),'slide_count':len(slides),'aspect_ratio':'16:9','design_tokens':tokens.to_dict(),
            'visual_audit':report,'motion':motion_report,'editable_native_elements':True,'asset_provenance':plan.get('asset_sources',{}),
            'motion_verification':'V1_XML_DECLARED_ONLY','runtime_verification':'not_tested','interaction_policy':interaction_policy}
