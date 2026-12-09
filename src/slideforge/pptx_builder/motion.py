"""PowerPoint Open XML motion compiler.

XML declarations are not runtime playback proof. All authored sequences are
presenter-driven: each animation group advances on onNext, never by elapsed time.
"""
from __future__ import annotations
from pptx.oxml.xmlchemy import OxmlElement
from pptx.oxml.ns import qn
from lxml import etree

NS_P='http://schemas.openxmlformats.org/presentationml/2006/main'
NS_MC='http://schemas.openxmlformats.org/markup-compatibility/2006'
NS_P159='http://schemas.microsoft.com/office/powerpoint/2015/09/main'

# Filter strings used by PowerPoint's p:animEffect. Unsupported/ambiguous effects
# are intentionally downgraded instead of emitting speculative XML.
_EFFECTS = {
    ('entrance','fade'): ('in','fade'),
    ('entrance','fly_in'): ('in','fly(fromLeft)'),
    ('entrance','wipe'): ('in','wipe(left)'),
    ('entrance','zoom'): ('in','zoom(in)'),
    ('exit','fade'): ('out','fade'),
    ('exit','fly_out'): ('out','fly(toRight)'),
    ('exit','wipe'): ('out','wipe(right)'),
    ('exit','zoom'): ('out','zoom(out)'),
    ('emphasis','flash'): ('none','flash'),
    ('emphasis','teeter'): ('none','teeter'),
    ('emphasis','grow_shrink'): ('none','grow'),
}


def _remove(slide,tag):
    for node in list(slide._element):
        if node.tag==qn(tag): slide._element.remove(node)


def _insert_ordered(slide,node):
    insert_at=len(slide._element)
    for i,el in enumerate(slide._element):
        if el.tag in {qn('p:timing'),qn('p:extLst')}:
            insert_at=i; break
    slide._element.insert(insert_at,node)


def apply_transition(slide, transition: dict|None, *, morph_eligible=False):
    if not transition: return {'declared':False,'effect':None,'verification':'V0_CONCEPT_ONLY','runtime_tested':False}
    requested=str(transition.get('effect',transition.get('type',transition.get('transition','fade')))).lower()
    effect=requested; fallback=None
    if requested=='morph' and not morph_eligible:
        effect='fade'; fallback='Morph downgraded to Fade: no compatible persistent object identity'
    if effect not in {'fade','push','cut','morph'}:
        effect='fade'; fallback=f'Unsupported transition {requested}; fallback to Fade'
    _remove(slide,'p:transition')
    if effect=='morph':
        ac=etree.Element(f'{{{NS_MC}}}AlternateContent',nsmap={'mc':NS_MC,'p':NS_P,'p159':NS_P159})
        choice=etree.SubElement(ac,f'{{{NS_MC}}}Choice'); choice.set('Requires','p159')
        trans=etree.SubElement(choice,f'{{{NS_P}}}transition'); trans.set('spd','slow'); trans.set('advClick','1')
        morph=etree.SubElement(trans,f'{{{NS_P159}}}morph'); morph.set('option','byObject')
        fb=etree.SubElement(ac,f'{{{NS_MC}}}Fallback')
        fallback_trans=etree.SubElement(fb,f'{{{NS_P}}}transition'); fallback_trans.set('advClick','1')
        etree.SubElement(fallback_trans,f'{{{NS_P}}}fade')
        _insert_ordered(slide,ac)
        return {'declared':True,'effect':'morph','requested':requested,'fallback':'Fade for clients without p159 Morph support',
                'verification':'V1_XML_DECLARED','runtime_tested':False,'xml_pattern':'mc:AlternateContent / p159:morph / p:fade fallback'}
    node=OxmlElement('p:transition'); node.set('spd','med'); node.set('advClick','1')
    if effect=='fade': child=OxmlElement('p:fade')
    elif effect=='push':
        child=OxmlElement('p:push'); direction=str(transition.get('direction','left')).lower()
        child.set('dir',{'left':'l','right':'r','up':'u','down':'d','l':'l','r':'r','u':'u','d':'d'}.get(direction,'l'))
    else: child=OxmlElement('p:cut')
    node.append(child); _insert_ordered(slide,node)
    return {'declared':True,'effect':effect,'requested':requested,'fallback':fallback,'verification':'V1_XML_DECLARED','runtime_tested':False,'trigger':'presenter_click'}


def apply_click_animation_sequence(slide, events: list[dict], *, max_events=12):
    """Compile explicit target/effect events into one click-stepped main sequence.

    Event format: {shape_id: int, kind: entrance|emphasis|exit, effect: name,
    duration_ms?: int}. Each event consumes one presenter Next action. No timed
    stagger, withPrevious, afterPrevious, media playback, or auto-advance is emitted.
    """
    resolved=[]; skipped=[]
    shapes={s.shape_id:s for s in slide.shapes}
    for index,event in enumerate(events[:max_events]):
        sid=event.get('shape_id'); kind=str(event.get('kind','entrance')).lower(); effect=str(event.get('effect','fade')).lower()
        mapping=_EFFECTS.get((kind,effect))
        if sid not in shapes:
            skipped.append({'index':index,'reason':'unknown_shape_id','shape_id':sid}); continue
        if mapping is None:
            skipped.append({'index':index,'reason':'unsupported_effect','kind':kind,'effect':effect}); continue
        duration=max(100,min(3000,int(event.get('duration_ms',420))))
        resolved.append((int(sid),kind,effect,mapping,duration))
    if not resolved:
        return {'declared':False,'event_count':0,'skipped':skipped,'trigger_policy':'click_only','verification':'V0_CONCEPT_ONLY','runtime_tested':False}

    _remove(slide,'p:timing')
    timing=OxmlElement('p:timing'); tn=OxmlElement('p:tnLst'); par=OxmlElement('p:par')
    root=OxmlElement('p:cTn'); root.set('id','1'); root.set('dur','indefinite'); root.set('restart','never'); root.set('nodeType','tmRoot')
    child_list=OxmlElement('p:childTnLst'); seq=OxmlElement('p:seq'); seq.set('concurrent','1'); seq.set('nextAction','seek')
    main=OxmlElement('p:cTn'); main.set('id','2'); main.set('dur','indefinite'); main.set('nodeType','mainSeq')
    main_children=OxmlElement('p:childTnLst'); next_id=10
    for sid,kind,effect,(transition,filter_name),duration in resolved:
        item=OxmlElement('p:par'); ct=OxmlElement('p:cTn'); ct.set('id',str(next_id)); next_id+=1
        ct.set('fill','hold'); ct.set('nodeType','clickEffect')
        st=OxmlElement('p:stCondLst'); cond=OxmlElement('p:cond'); cond.set('delay','0'); st.append(cond); ct.append(st)
        inner=OxmlElement('p:childTnLst'); anim=OxmlElement('p:animEffect'); anim.set('transition',transition); anim.set('filter',filter_name)
        behavior=OxmlElement('p:cBhvr'); anim_ct=OxmlElement('p:cTn'); anim_ct.set('id',str(next_id)); next_id+=1
        anim_ct.set('dur',str(duration)); anim_ct.set('fill','hold')
        target=OxmlElement('p:tgtEl'); sp=OxmlElement('p:spTgt'); sp.set('spid',str(sid)); target.append(sp)
        attrs=OxmlElement('p:attrNameLst'); attr=OxmlElement('p:attrName'); attr.text='style.visibility'; attrs.append(attr)
        behavior.append(anim_ct); behavior.append(target); behavior.append(attrs); anim.append(behavior)
        inner.append(anim); ct.append(inner); item.append(ct); main_children.append(item)
    main.append(main_children)
    for tag,evt in [('p:nextCondLst','onNext'),('p:prevCondLst','onPrev')]:
        cond_list=OxmlElement(tag); cond=OxmlElement('p:cond'); cond.set('evt',evt); cond.set('delay','0')
        target=OxmlElement('p:tgtEl'); slide_target=OxmlElement('p:sldTgt'); target.append(slide_target); cond.append(target); cond_list.append(cond); main.append(cond_list)
    seq.append(main); child_list.append(seq); root.append(child_list); par.append(root); tn.append(par); timing.append(tn)
    _insert_ordered(slide,timing)
    return {'declared':True,'event_count':len(resolved),'events':[{'shape_id':sid,'kind':k,'effect':e,'duration_ms':d} for sid,k,e,_,d in resolved],
            'skipped':skipped,'trigger_policy':'one presenter click per event; onNext/onPrev; no timed autoplay',
            'verification':'V1_XML_DECLARED','runtime_tested':False,'supported_kinds':['entrance','emphasis','exit']}


def apply_simple_entrance(slide, enabled=False, *, max_targets=5, duration_ms=420, stagger_ms=0):
    """Backward-compatible wrapper: build a click-stepped fade sequence."""
    if not enabled:
        return {'declared':False,'verification':'V0_CONCEPT_ONLY','target_count':0,'trigger_policy':'click_only'}
    targets=[]
    for shape in slide.shapes:
        if not getattr(shape,'has_text_frame',False): continue
        if not shape.text_frame.text.strip(): continue
        targets.append(shape)
        if len(targets)>=max_targets: break
    events=[{'shape_id':s.shape_id,'kind':'entrance','effect':'fade','duration_ms':duration_ms} for s in targets]
    result=apply_click_animation_sequence(slide,events,max_events=max_targets)
    result['target_count']=result.get('event_count',0); result['stagger_ms']=0
    result['trigger_policy']='one presenter click per reveal; no timed autoplay'
    return result
