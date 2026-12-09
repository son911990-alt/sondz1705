"""Content-aware layout and visual choice layer on top of the existing registry."""
from __future__ import annotations
from typing import Any
from slideforge.layout_registry.selection import LayoutSelectionEngine
from slideforge.layout_registry.registry import DEFAULT_REGISTRY, LayoutRegistry

LAYOUT_FAMILIES = {
 'full_bleed_photography': {'needs_image':True,'layouts':['L-01']},
 'editorial': {'layouts':['L-02','L-09']},
 'split_screen': {'layouts':['L-02','L-08']},
 'asymmetric_composition': {'layouts':['L-07','L-03']},
 'data_visualization': {'needs_data':True,'layouts':['L-06']},
 'timeline': {'needs_dates':True,'layouts':['L-04']},
 'infographic': {'layouts':['L-03','L-05']},
 'comparison': {'layouts':['L-08']},
 'process_diagram': {'layouts':['L-11']},
 'minimal_typography': {'layouts':['L-09']},
 'closing_statement': {'layouts':['L-12']},
}


EXTENDED_LAYOUTS = [
 {'layout_id':'L-13','name':'Full-bleed photography','description':'Full-canvas photograph with restrained overlay typography.','component_structure':'edge-to-edge photograph, title overlay and optional caption','zones':{'image':{'role':'full_bleed_image','x':0.0,'y':0.0,'w':1.0,'h':1.0},'title':{'role':'title_overlay','x':0.06,'y':0.16,'w':0.72,'h':0.5},'caption':{'role':'caption_overlay','x':0.06,'y':0.72,'w':0.72,'h':0.16}},'usage_conditions':['full_bleed_photography','hero_image'],'content_types':['photography','opening','visual_statement'],'visual_support':{'images':'required','charts':'none','infographics':'none'},'morph_support':'strong'},
 {'layout_id':'L-14','name':'Closing statement','description':'Closing headline over a dominant visual field.','component_structure':'full-bleed visual, closing headline and supporting line','zones':{'visual':{'role':'background_visual','x':0.0,'y':0.0,'w':1.0,'h':1.0},'headline':{'role':'closing_headline','x':0.07,'y':0.2,'w':0.76,'h':0.34},'support':{'role':'supporting_line','x':0.07,'y':0.62,'w':0.76,'h':0.14}},'usage_conditions':['closing_statement','visual_conclusion'],'content_types':['closing_statement','conclusion','statement'],'visual_support':{'images':'optional','charts':'none','infographics':'none'},'morph_support':'strong'},
]

class IntelligentLayoutEngine:
    def __init__(self, selector: LayoutSelectionEngine | None = None):
        self.selector = selector or LayoutSelectionEngine(LayoutRegistry(DEFAULT_REGISTRY.list_layouts() + EXTENDED_LAYOUTS))

    def choose(self, analysis: dict[str,Any], slide_plan: list[dict[str,Any]]):
        if not slide_plan: raise ValueError('slide_plan must contain at least one slide')
        enriched=[]
        for i, slide in enumerate(slide_plan,1):
            s=dict(slide)
            text=' '.join(str(s.get(k,'')) for k in ('title','text','content_summary','key_message')).lower()
            kind=s.get('content_type') or s.get('intent') or 'explanation'
            if s.get('visual_family'): family=s['visual_family']
            elif s.get('chart') or s.get('data'): family='data_visualization'
            elif s.get('dates') or any(c.isdigit() for c in text) and any(x in text for x in ('năm','year')): family='timeline'
            elif s.get('steps') or 'quy trình' in text: family='process_diagram'
            elif s.get('comparison') or 'so sánh' in text: family='comparison'
            elif s.get('image_path') and s.get('full_bleed'): family='full_bleed_photography'
            elif s.get('image_path'): family='asymmetric_composition'
            elif s.get('closing'): family='closing_statement'
            elif s.get('minimal'): family='minimal_typography'
            elif s.get('cards') or s.get('takeaways'): family='infographic'
            elif len(str(s.get('text','')).split())>45: family='editorial'
            else: family='split_screen'
            s['visual_family']=family
            s['content_type']=kind
            if family=='data_visualization': s['has_chart']=True
            if family in ('full_bleed_photography','asymmetric_composition'): s['has_image']=True
            if family=='process_diagram': s['has_process']=True
            enriched.append(s)
        brief={'design_decision':{'primary_style':{'style_id':'SF-05'}},'slide_plan':enriched}
        # Selection is performed inside each semantic family. This avoids the old failure mode
        # where a generic selector chose a layout, then a family clamp silently replaced it.
        results=[]; counts={}; recent=[]; prior_slides=[]
        for i,s in enumerate(enriched,1):
            family=s['visual_family']; candidates=LAYOUT_FAMILIES[family]['layouts']
            preferred=s.get('preferred_layout')
            if preferred and preferred not in candidates:
                raise ValueError(f"preferred_layout {preferred} is incompatible with visual_family {family}")
            ranked=[]
            for lid in candidates:
                record=self.selector.registry.get(lid)
                fit=self.selector._score(s,record)
                recent_count=sum(x['layout_id']==lid for x in recent[-3:])
                total_count=counts.get(lid,0)
                adjacent=bool(recent and recent[-1]['layout_id']==lid)
                same_layout_similarity=max((self.selector._similarity(s,old) for old,prev in zip(prior_slides[-3:],recent[-3:]) if prev['layout_id']==lid),default=0.0)
                similarity_cost=max(0.0,same_layout_similarity-.62)*8.0
                adjusted=fit - recent_count*2.0 - total_count*.45 - (4.0 if adjacent and len(candidates)>1 else 0.0) - similarity_cost
                ranked.append((adjusted,fit,lid,record,recent_count,total_count,adjacent))
            ranked.sort(key=lambda x:(-x[0],-x[1],x[2]))
            if preferred:
                chosen=next(x for x in ranked if x[2]==preferred)
            else:
                chosen=ranked[0]
            adjusted,fit,lid,record,recent_count,total_count,adjacent=chosen
            retained=total_count>0
            if retained and len(candidates)==1:
                reason=f"{family} requires {lid}; repetition retained because the family has one semantically valid layout."
            elif retained:
                reason=f"{lid} chosen for {family}; fit={fit:.1f}, recent reuse={recent_count}, total reuse={total_count}; repeated only because alternatives score lower."
            else:
                reason=f"{lid} chosen for {family}; fit={fit:.1f}; semantic family candidates={candidates}; no recent reuse."
            results.append({**s,'layout_id':lid,'layout_name':record['name'],'visual_family':family,
                            'selection_reason':reason,'selection_score':round(fit,3),'adjusted_selection_score':round(adjusted,3),
                            'repetition_avoided':bool(adjacent and not preferred),'repetition_retained':retained,
                            'similarity_to_previous':round(self.selector._similarity(s, enriched[i-2]),3) if i>1 else 0.0})
            recent.append({'layout_id':lid,'slide_number':s.get('slide_number',i)}); prior_slides.append(s); counts[lid]=counts.get(lid,0)+1
        repeats=sum(a['layout_id']==b['layout_id'] for a,b in zip(results,results[1:]))
        return {'engine':'SLIDEFORGE Intelligent Layout Engine','slides':results,
                'layout_diversity':len({x['layout_id'] for x in results}),
                'consecutive_repeats':repeats,'layout_counts':dict(sorted(counts.items())),
                'family_counts':{f:sum(x['visual_family']==f for x in results) for f in LAYOUT_FAMILIES}}
