"""Deterministic visual-quality and layout diagnostics for editable PPTX files.

This module audits geometry and content density without flattening or rewriting slides.
It deliberately treats provenance footers as metadata, not body typography.
"""
from __future__ import annotations
from collections import Counter
from pathlib import Path
from typing import Any
from PIL import Image, ImageFilter
import statistics
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

EMU = 914400


def _font_sizes(shape) -> list[float]:
    sizes=[]
    if not getattr(shape, 'has_text_frame', False): return sizes
    for para in shape.text_frame.paragraphs:
        if para.font.size: sizes.append(para.font.size.pt)
        for run in para.runs:
            if run.font.size: sizes.append(run.font.size.pt)
    return sizes


def _text_fit(shape) -> dict[str, Any] | None:
    if not getattr(shape, 'has_text_frame', False): return None
    tf=shape.text_frame
    paras=[p for p in tf.paragraphs if p.text.strip()]
    if not paras: return None
    sizes=_font_sizes(shape)
    size=min(sizes) if sizes else 16.0
    total_lines=0
    for para in paras:
        psize=min([r.font.size.pt for r in para.runs if r.font.size] or [size])
        usable=max(.15, shape.width/EMU-(tf.margin_left+tf.margin_right)/EMU)
        per_line=max(1,int(usable*72/(psize*.52)))
        total_lines += max(1,(len(para.text)+per_line-1)//per_line)
    usable_h=max(.08,shape.height/EMU-(tf.margin_top+tf.margin_bottom)/EMU)
    estimate=total_lines*size*1.22/72
    return {'estimated_lines':total_lines,'estimated_height_in':round(estimate,3),
            'available_height_in':round(usable_h,3),'smallest_font_pt':round(size,1),
            'likely_overflow':estimate>usable_h*1.08}


def _luminance(rgb) -> float:
    vals=[]
    for c in rgb:
        v=c/255.0
        vals.append(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4)
    return .2126*vals[0]+.7152*vals[1]+.0722*vals[2]


def _contrast_ratio(fg, bg) -> float:
    a,b=sorted((_luminance(fg),_luminance(bg)),reverse=True)
    return (a+.05)/(b+.05)


def _rgb_tuple(value):
    try: return tuple(int(value[i:i+2],16) for i in (0,2,4))
    except Exception: return None


def _slide_visual_review(slide, slide_no: int, sw: int, sh: int, text_chars: int, text_objects: int, image_count: int, body_fonts: list[float], occupied_area: float, layout_row: dict | None = None) -> dict[str, Any]:
    shapes=list(slide.shapes)
    text_shapes=[x for x in shapes if getattr(x,'has_text_frame',False) and x.text_frame.text.strip() and not x.name.startswith('SOURCE_TRACE_')]
    title_shapes=[x for x in text_shapes if any(k in x.name.lower() for k in ('title','headline','hero-title','deck-title'))]
    if not title_shapes and len(text_shapes)==1: title_shapes=text_shapes[:1]
    title_font=max((_font_sizes(x) or [0])[0] for x in title_shapes) if title_shapes else None
    body_font=max(body_fonts) if body_fonts else None
    # Density uses normalized occupied shape area plus text/element load; overlapping objects
    # are intentionally not summed beyond the canvas to avoid false penalties for layered design.
    occupancy=min(1.0, occupied_area/max(1,sw*sh))
    density_score=100
    density_evidence=[]
    if text_chars < 45 and len(shapes) < 6:
        density_score=68; density_evidence.append('Very few text characters and editable elements; likely under-filled slide.')
    elif text_chars >= 100 and 6 <= len(shapes) < 15 and occupancy < .27 and not image_count and not any(x.has_chart for x in shapes):
        density_score=72; density_evidence.append(f'Under-filled composition: occupancy {occupancy:.2f}, {len(shapes)} editable elements, no image or chart; inspect intentional whitespace.')
    elif text_chars > 850 or text_objects > 22 or occupancy > .88:
        density_score=62; density_evidence.append(f'High content load: {text_chars} characters, {text_objects} text objects, occupancy {occupancy:.2f}.')
    elif text_chars > 650 or text_objects > 17 or occupancy > .76:
        density_score=82; density_evidence.append(f'Elevated content load: {text_chars} characters, {text_objects} text objects, occupancy {occupancy:.2f}.')
    else:
        density_evidence.append(f'Balanced estimated load: {text_chars} characters, {text_objects} text objects, occupancy {occupancy:.2f}.')

    hierarchy_score=100; hierarchy_evidence=[]
    if title_font is None:
        hierarchy_score=78; hierarchy_evidence.append('No identifiable title text shape; hierarchy cannot be fully verified.')
    else:
        body_candidates=[] if len(text_shapes)==1 and title_shapes else [v for v in body_fonts if v and (title_font is None or v < title_font)]
        if body_candidates:
            ratio=title_font/max(body_candidates)
            if ratio < 1.15: hierarchy_score=72; hierarchy_evidence.append(f'Title/body font ratio {ratio:.2f}; headline separation is weak.')
            else: hierarchy_evidence.append(f'Title/body font ratio {ratio:.2f}; title is visually differentiated.')
        else: hierarchy_evidence.append(f'Title detected at {title_font:.1f}pt; body hierarchy unavailable or single-level.')

    typography_score=100; typography_evidence=[]
    if body_fonts:
        low=min(body_fonts); high=max(body_fonts)
        if low < 9: typography_score=45; typography_evidence.append(f'Body/caption minimum {low:.1f}pt is below 9pt floor.')
        elif low < 11: typography_score=78; typography_evidence.append(f'Smallest non-trace text is {low:.1f}pt; legibility should be reviewed.')
        else: typography_evidence.append(f'Non-trace font range {low:.1f}–{high:.1f}pt.')
    else: typography_evidence.append('No non-trace body text to assess.')

    alignment_score=100; alignment_evidence=[]
    # Count only severe canvas-bound violations here; detailed overflow remains a hard error above.
    out=sum(1 for x in shapes if x.left < -EMU//100 or x.top < -EMU//100 or x.left+x.width > sw+EMU//100 or x.top+x.height > sh+EMU//100)
    if out: alignment_score=max(30,100-out*25); alignment_evidence.append(f'{out} object(s) exceed slide safe bounds.')
    else: alignment_evidence.append('All editable objects remain inside slide canvas.')
    xs=[round(x.left/EMU,1) for x in shapes if x.width>0]
    left_margin=sum(1 for x in xs if x<=.12)
    alignment_evidence.append(f'{left_margin}/{len(xs)} objects share the left safe-area rail (≤0.12in normalized threshold).')

    consistency_score=100; consistency_evidence=[]
    if body_fonts:
        unique=sorted(set(round(x,1) for x in body_fonts))
        if len(unique)>8: consistency_score=82; consistency_evidence.append(f'{len(unique)} distinct non-trace font sizes; consider consolidating type scale.')
        else: consistency_evidence.append(f'{len(unique)} distinct non-trace font sizes; within a compact type scale.')
    else: consistency_evidence.append('Typography consistency not measurable on text-free slide.')

    if not image_count:
        image_review={'status':'not_applicable','score':None,'evidence':'No image on slide.'}
    elif layout_row and layout_row.get('image_relevance_score') is not None:
        image_review={'status':'scored_from_asset_semantics','score':float(layout_row['image_relevance_score']),
                      'evidence':layout_row.get('image_relevance_evidence','Asset semantic evidence supplied by the layout plan.')}
    else:
        image_review={'status':'unverified','score':None,
                      'evidence':'Image-to-message relevance requires semantic asset metadata; image geometry and resolution are checked separately.'}
    contrast_ratios=[]; contrast_failures=[]
    try:
        bg_rgb=slide.background.fill.fore_color.rgb
        slide_bg=_rgb_tuple(str(bg_rgb)) if bg_rgb else (7,26,34)
    except Exception: slide_bg=(7,26,34)
    for shp in text_shapes:
        for para in shp.text_frame.paragraphs:
            for run in para.runs:
                try:
                    fg=run.font.color.rgb
                    fg_rgb=_rgb_tuple(str(fg)) if fg else None
                    if not fg_rgb: continue
                    bg=slide_bg
                    try:
                        fill=shp.fill.fore_color.rgb
                        if fill: bg=_rgb_tuple(str(fill)) or slide_bg
                    except Exception: pass
                    ratio=_contrast_ratio(fg_rgb,bg); contrast_ratios.append(ratio)
                    size=run.font.size.pt if run.font.size else 12
                    minimum=3.0 if size>=18 else 4.5
                    if ratio<minimum: contrast_failures.append({'shape':shp.name,'ratio':round(ratio,2),'minimum':minimum,'font_pt':round(size,1)})
                except Exception: continue
    contrast_score=100 if not contrast_failures else max(35,100-15*len(contrast_failures))
    contrast_evidence=(f'{len(contrast_ratios)} text runs checked; minimum contrast {min(contrast_ratios):.2f}:1; all checked runs meet WCAG AA size thresholds.' if contrast_ratios and not contrast_failures else
                       f'{len(contrast_failures)} text run(s) below estimated contrast threshold.' if contrast_failures else
                       'Text color contrast unavailable for theme-inherited runs; no automatic claim made.')
    metrics={'visual_hierarchy':hierarchy_score,'layout_suitability':float(layout_row.get('layout_suitability_score',100)) if layout_row else 100,
             'content_density':density_score,'typography':typography_score,'image_relevance':image_review['score'],
             'alignment':alignment_score,'consistency':consistency_score,'contrast':contrast_score}
    scored=[v for v in metrics.values() if v is not None]
    score=round(sum(scored)/max(1,len(scored)),1)
    return {'slide':slide_no,'score':score,'components':metrics,
            'evidence':{'visual_hierarchy':hierarchy_evidence,'layout_suitability':layout_row.get('selection_reason') if layout_row else 'No layout metadata supplied; neutral score, not an observed suitability claim.',
                        'content_density':density_evidence,'typography':typography_evidence,
                        'image_relevance':image_review,'alignment':alignment_evidence,'consistency':consistency_evidence,'contrast':[contrast_evidence,contrast_failures]}}


def inspect_visual_quality(pptx_path: str | Path, layout_audit: str | Path | None = None,
                           min_body_font_pt: float = 9.0, min_image_ppi: float = 90.0) -> dict[str, Any]:
    path=Path(pptx_path)
    if not path.is_file():
        return {'valid':False,'score':0,'errors':[{'code':'PPTX_MISSING','message':str(path)}], 'warnings':[]}
    prs=Presentation(str(path)); sw,sh=prs.slide_width,prs.slide_height
    errors=[]; warnings=[]; slide_rows=[]; fonts=[]; images=[]; visual_reviews=[]
    for idx, slide in enumerate(prs.slides,1):
        text_chars=0; text_objects=0; body_fonts=[]; slide_images=0; content_area=0; occupied=[]
        for shape in slide.shapes:
            if shape.left < -EMU//100 or shape.top < -EMU//100 or shape.left+shape.width > sw+EMU//100 or shape.top+shape.height > sh+EMU//100:
                errors.append({'slide':idx,'code':'OUT_OF_BOUNDS','shape':shape.name})
            content_area += max(0,shape.width)*max(0,shape.height)
            if shape.width>0 and shape.height>0 and (shape.width*shape.height)<(sw*sh*.80): occupied.append((shape.left,shape.top,shape.left+shape.width,shape.top+shape.height))
            if getattr(shape,'has_text_frame',False):
                raw='\n'.join(p.text for p in shape.text_frame.paragraphs).strip()
                if raw:
                    text_objects+=1; text_chars+=len(raw)
                    fit=_text_fit(shape)
                    is_trace=shape.name.startswith('SOURCE_TRACE_') or shape.name.startswith('!!source-trace')
                    if is_trace and fit and fit['smallest_font_pt'] < 10.5:
                        warnings.append({'slide':idx,'code':'SOURCE_TRACE_FONT_TOO_SMALL','shape':shape.name,'font_pt':fit['smallest_font_pt'],'recommended_minimum_pt':10.5})
                    if fit and fit['likely_overflow'] and not is_trace:
                        errors.append({'slide':idx,'code':'TEXT_OVERFLOW_RISK','shape':shape.name,**fit})
                    if fit and fit['smallest_font_pt'] < min_body_font_pt and not is_trace:
                        errors.append({'slide':idx,'code':'BODY_FONT_TOO_SMALL','shape':shape.name,'font_pt':fit['smallest_font_pt'],'minimum_pt':min_body_font_pt})
                    if not is_trace: body_fonts.extend(_font_sizes(shape))
            if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                slide_images+=1
                try:
                    blob=shape.image.blob
                    import io
                    with Image.open(io.BytesIO(blob)) as im:
                        iw,ih=im.size
                        edge=im.convert('L').resize((256, max(3,round(256*ih/iw)))).filter(ImageFilter.Kernel((3,3),[-1,-1,-1,-1,8,-1,-1,-1,-1],scale=1))
                        if edge.width>2 and edge.height>2: edge=edge.crop((1,1,edge.width-1,edge.height-1))
                        pixels=list(edge.get_flattened_data())
                        sharpness=round(statistics.pvariance(pixels),1) if pixels else 0.0
                    ppi=min(iw/max(shape.width/EMU,.01), ih/max(shape.height/EMU,.01))
                    source_aspect=iw/max(ih,1); display_aspect=shape.width/max(shape.height,1)
                    crop=(float(shape.crop_left)+float(shape.crop_right)+float(shape.crop_top)+float(shape.crop_bottom))
                    aspect_mismatch=abs(display_aspect/source_aspect-1)>.02
                    row={'slide':idx,'shape':shape.name,'pixels':[iw,ih], 'source_aspect':round(source_aspect,3),
                         'display_aspect':round(display_aspect,3),'crop_applied':crop>.01,
                         'aspect_handling':'intentional_crop' if aspect_mismatch and crop>.01 else 'native_ratio' if not aspect_mismatch else 'possible_stretch',
                         'effective_ppi':round(ppi,1),'edge_variance':sharpness}
                    images.append(row)
                    if ppi < min_image_ppi:
                        errors.append({'slide':idx,'code':'LOW_RESOLUTION_IMAGE',**row,'minimum_ppi':min_image_ppi})
                    if aspect_mismatch and crop<=.01:
                        errors.append({'slide':idx,'code':'IMAGE_ASPECT_STRETCH_RISK',**row})
                    if sharpness < 15:
                        warnings.append({'slide':idx,'code':'LOW_SHARPNESS_IMAGE_REVIEW',**row,'threshold':15})
                except Exception as exc:
                    warnings.append({'slide':idx,'code':'IMAGE_METADATA_UNREADABLE','shape':shape.name,'detail':str(exc)})
        if not text_objects and not slide_images and not any(s.has_chart for s in slide.shapes):
            errors.append({'slide':idx,'code':'EMPTY_CONTENT_SLIDE'})
        # A title over a picture needs an explicit backing panel for contrast/readability.
        title_shapes=[s for s in slide.shapes if getattr(s,'has_text_frame',False) and s.text_frame.text.strip() and any(k in s.name.lower() for k in ('deck-title','title','headline'))]
        pictures=[s for s in slide.shapes if s.shape_type==MSO_SHAPE_TYPE.PICTURE]
        for title in title_shapes:
            overlaps=[p for p in pictures if title.left < p.left+p.width and p.left < title.left+title.width and title.top < p.top+p.height and p.top < title.top+title.height]
            if overlaps:
                backed=any(p.name=='!!title-backplate' and p.left<=title.left and p.top<=title.top and p.left+p.width>=title.left+title.width and p.top+p.height>=title.top+title.height for p in slide.shapes)
                if not backed:
                    warnings.append({'slide':idx,'code':'TITLE_OVER_IMAGE_WITHOUT_BACKPLATE','shape':title.name,'overlapping_images':[p.name for p in overlaps]})
        # Approximate occupied area from union of rectangles (grid sampling avoids double-counting overlays).
        gx=gy=40; occupied_cells=0
        for yy in range(gy):
            py=int(sh*(yy+.5)/gy)
            for xx in range(gx):
                px=int(sw*(xx+.5)/gx)
                if any(a<=px<=c and b<=py<=d for a,b,c,d in occupied): occupied_cells+=1
        occupancy=occupied_cells/(gx*gy)
        has_chart=any(s.has_chart for s in slide.shapes)
        density='sparse' if ((text_chars<45 and len(slide.shapes)<7) or (text_chars>=100 and 6<=len(slide.shapes)<15 and occupancy<.27 and not slide_images and not has_chart)) else 'dense' if text_chars>850 or text_objects>22 or occupancy>.88 else 'elevated' if text_chars>650 or text_objects>17 or occupancy>.76 else 'balanced'
        slide_rows.append({'slide':idx,'shape_count':len(slide.shapes),'text_objects':text_objects,
                           'text_characters':text_chars,'images':slide_images,'occupied_area_ratio':round(occupancy,3),
                           'density':density,
                           'median_body_font_pt':round(sorted(body_fonts)[len(body_fonts)//2],1) if body_fonts else None})
    layout={}; layout_by_slide={}
    if layout_audit and Path(layout_audit).is_file():
        import json
        loaded=json.loads(Path(layout_audit).read_text(encoding='utf-8'))
        rows=loaded.get('slides',[]) if isinstance(loaded,dict) else loaded
        layout_by_slide={int(r.get('slide_number',r.get('slide',i+1))):r for i,r in enumerate(rows)}
        counts=Counter(str(r.get('layout_id') or r.get('layout_family') or 'unknown') for r in rows)
        layout={'slide_count':len(rows),'layout_counts':dict(counts),'unique_layouts':len(counts),
                'repeated_layouts':{k:v for k,v in counts.items() if v>=3},
                'consecutive_repeats':sum(1 for a,b in zip(rows,rows[1:]) if a.get('layout_id')==b.get('layout_id')),
                'recommendations':[]}
        for key,count in counts.items():
            if count>=3:
                layout['recommendations'].append({'layout':key,'count':count,'action':'Vary only when content intent differs; consider an alternate editorial, comparison, or diagram composition.'})
        if len(rows)>=10 and len(counts)/len(rows)<.35:
            warnings.append({'code':'LOW_LAYOUT_DIVERSITY','unique_layouts':len(counts),'slides':len(rows)})
    for row in slide_rows:
        idx=row['slide']
        slide_obj=prs.slides[idx-1]
        # Reconstruct body font sizes excluding source trace footer metadata.
        body=[]
        for shp in slide_obj.shapes:
            if getattr(shp,'has_text_frame',False) and shp.text_frame.text.strip() and not (shp.name.startswith('SOURCE_TRACE_') or shp.name.startswith('!!source-trace')):
                body.extend(_font_sizes(shp))
        visual_reviews.append(_slide_visual_review(slide_obj,idx,sw,sh,row['text_characters'],row['text_objects'],row['images'],body,
            row['occupied_area_ratio']*sw*sh,layout_by_slide.get(idx)))
    hard_score=max(0,100-20*len(errors)-2*len(warnings))
    mean_slide_score=round(sum(x['score'] for x in visual_reviews)/max(1,len(visual_reviews)),1)
    score=round(hard_score*.55+mean_slide_score*.45,1)
    if any(x['score']<60 for x in visual_reviews): warnings.append({'code':'CRITICAL_SLIDE_VISUAL_SCORE','slides':[x['slide'] for x in visual_reviews if x['score']<60]})
    if any(x['components'].get('contrast',100)<100 for x in visual_reviews): warnings.append({'code':'LOW_CONTRAST_TEXT','slides':[x['slide'] for x in visual_reviews if x['components'].get('contrast',100)<100]})
    return {'valid':not errors and not any(x['score']<60 for x in visual_reviews),'score':score,'hard_check_score':hard_score,'mean_slide_visual_score':mean_slide_score,
            'slide_visual_reviews':visual_reviews,'thresholds':{'minimum_body_font_pt':min_body_font_pt,'minimum_effective_image_ppi':min_image_ppi,'minimum_slide_visual_score':60},
            'slide_count':len(prs.slides),'dimensions_inches':[round(sw/EMU,3),round(sh/EMU,3)],
            'errors':errors,'warnings':warnings,'slides':slide_rows,'images':images,'layout_analysis':layout,
            'metrics':{'body_text_objects':sum(x['text_objects'] for x in slide_rows),
                       'images':len(images),'total_text_characters':sum(x['text_characters'] for x in slide_rows)},
            'visual_review_status':'AUTOMATED_STRUCTURAL_REVIEW_ONLY; human contact-sheet and PowerPoint review remain required',
            'scope':'Deterministic PPTX geometry, title/image backing, under-filled composition, text-fit heuristic, font floor, image effective-resolution, layout diversity, and evidence-backed slide-level visual review. Image-message semantic relevance remains unverified unless asset semantics are supplied; automated scoring is not a substitute for human review in PowerPoint.'}
