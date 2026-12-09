"""Structural and heuristic visual QA for editable PPTX files."""
from __future__ import annotations
from pathlib import Path
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE


def _estimate_text_fit(shape):
    if not getattr(shape,'has_text_frame',False): return None
    tf=shape.text_frame; total_lines=0; smallest=None; text=''
    for para in tf.paragraphs:
        text+=para.text+'\n'
        sizes=[r.font.size.pt for r in para.runs if r.font.size]
        if para.font.size: sizes.append(para.font.size.pt)
        size=max(sizes) if sizes else 16
        smallest=min(smallest,size) if smallest else size
        chars=max(1,len(para.text))
        usable=max(.2,shape.width/914400-(tf.margin_left+tf.margin_right)/914400)
        approx_per_line=max(1,int(usable*72/(size*.52)))
        total_lines+=max(1,(chars+approx_per_line-1)//approx_per_line)
    if not text.strip() or len(text.strip()) == 1: return None
    size=smallest or 16
    usable_h=max(.1,shape.height/914400-(tf.margin_top+tf.margin_bottom)/914400)
    estimated_h=total_lines*size*1.22/72
    return {'text':text.strip(),'estimated_lines':total_lines,'estimated_height_in':round(estimated_h,3),'available_height_in':round(usable_h,3),'smallest_font_pt':round(size,1),'likely_overflow':estimated_h>usable_h*1.08}


def inspect_pptx(path):
    p=Path(path); issues=[]
    if not p.is_file(): return {'valid':False,'errors':['PPTX file missing'],'warnings':[],'slide_count':0}
    try: prs=Presentation(str(p))
    except Exception as exc: return {'valid':False,'errors':[f'Cannot open PPTX: {exc}'],'warnings':[],'slide_count':0}
    font_names=set(); image_count=0; chart_count=0; text_count=0; per_slide=[]
    for i,slide in enumerate(prs.slides,1):
        slide_text=0; slide_images=0
        if len(slide.shapes)==0: issues.append({'slide':i,'severity':'error','code':'EMPTY_SLIDE','message':'Slide contains no shapes'})
        for sh in slide.shapes:
            if sh.left < -1000 or sh.top < -1000 or sh.left+sh.width > prs.slide_width+1000 or sh.top+sh.height > prs.slide_height+1000:
                issues.append({'slide':i,'severity':'warning','code':'OUT_OF_BOUNDS','shape':sh.name})
            if sh.shape_type==MSO_SHAPE_TYPE.PICTURE:
                image_count+=1; slide_images+=1
            if sh.shape_type==MSO_SHAPE_TYPE.CHART: chart_count+=1
            if getattr(sh,'has_text_frame',False):
                fit=_estimate_text_fit(sh)
                if fit:
                    text_count+=1; slide_text+=1
                    for para in sh.text_frame.paragraphs:
                        for run in para.runs:
                            if run.font.name: font_names.add(run.font.name)
                    if fit['likely_overflow']:
                        issues.append({'slide':i,'severity':'warning','code':'POSSIBLE_TEXT_OVERFLOW','shape':sh.name,**fit})
                    if fit['smallest_font_pt']<7.5:
                        issues.append({'slide':i,'severity':'warning','code':'SMALL_FONT','shape':sh.name,'font_pt':fit['smallest_font_pt']})
            if sh.shape_type==MSO_SHAPE_TYPE.PICTURE and (sh.width==0 or sh.height==0):
                issues.append({'slide':i,'severity':'error','code':'INVALID_IMAGE_GEOMETRY','shape':sh.name})
        per_slide.append({'slide':i,'shape_count':len(slide.shapes),'text_objects':slide_text,'images':slide_images})
    errors=[x for x in issues if x['severity']=='error']; warnings=[x for x in issues if x['severity']=='warning']
    return {'valid':not errors,'errors':errors,'warnings':warnings,'slide_count':len(prs.slides),
            'dimensions_inches':[round(prs.slide_width/914400,3),round(prs.slide_height/914400,3)],
            'file_size_bytes':p.stat().st_size,'text_objects':text_count,'image_count':image_count,
            'native_chart_count':chart_count,'font_families':sorted(font_names),'slides':per_slide,
            'qa_scope':'PPTX structural and heuristic checks; rendered visual inspection is reported separately.'}
