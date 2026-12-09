"""Rule-based layout selection consuming the DDE Design Brief contract."""
from __future__ import annotations
from typing import Any
from .registry import DEFAULT_REGISTRY, LayoutRegistry

class LayoutSelectionError(ValueError): pass

# Canonical mapping table from DESIGN INTELLIGENCE IMPLEMENTATION V1.0.
DEFAULT_MAP = {
 'opening':'L-01','one_big_idea':'L-01','definition':'L-02','explanation':'L-02',
 'classification':'L-03','roles':'L-03','chronology':'L-04','biography':'L-04','history':'L-04',
 'structure':'L-05','relationship':'L-05','statistics':'L-06','trend':'L-06','quantitative':'L-06',
 'visual_story':'L-07','archival':'L-07','photo_narrative':'L-07','comparison':'L-08','pros_cons':'L-08',
 'options':'L-08','quotation':'L-09','key_message':'L-09','chapter':'L-10','section_transition':'L-10',
 'steps':'L-11','workflow':'L-11','mechanism':'L-11','conclusion':'L-12','action':'L-12','recap':'L-12',
 'summary':'L-12'
}

class LayoutSelectionEngine:
    def __init__(self, registry: LayoutRegistry = DEFAULT_REGISTRY): self.registry=registry

    def _validate_brief(self, brief):
        if not isinstance(brief,dict): raise LayoutSelectionError('Design Brief must be a JSON object.')
        decision=brief.get('design_decision')
        if not isinstance(decision,dict) or not isinstance(decision.get('primary_style'),dict):
            raise LayoutSelectionError('Design Brief must contain design_decision.primary_style.')
        plan=brief.get('slide_plan',[])
        if not isinstance(plan,list): raise LayoutSelectionError('Design Brief slide_plan must be a list.')
        return plan

    def _score(self, slide: dict[str,Any], layout: dict[str,Any]) -> float:
        intent=str(slide.get('intent','')).lower().replace(' ','_')
        ctype=str(slide.get('content_type','')).lower().replace(' ','_')
        explicit=slide.get('preferred_layout') or slide.get('layout_id')
        if explicit == layout['layout_id']: return 100.0
        score=0.0
        mapping=DEFAULT_MAP.get(ctype) or DEFAULT_MAP.get(intent)
        if mapping==layout['layout_id']: score+=8.0
        if ctype in layout['content_types']: score+=5.0
        if intent in layout['usage_conditions']: score+=3.0
        text=' '.join(str(slide.get(k,'')) for k in ('title','key_message','content_summary','text','intent','content_type')).lower()
        for term in layout['content_types']:
            if term.replace('_',' ') in text: score+=1.0
        words=len(str(slide.get('text') or slide.get('content_summary') or '').split())
        if words>110 and layout['layout_id'] in ('L-03','L-09'): score-=2.0
        if words>150 and layout['layout_id'] in ('L-01','L-09','L-10'): score-=3.0
        if slide.get('has_chart') and layout['layout_id']=='L-06': score+=5.0
        if slide.get('has_image') and layout['layout_id']=='L-07': score+=3.0
        if slide.get('has_process') and layout['layout_id']=='L-11': score+=4.0
        return score

    @staticmethod
    def _tokens(slide: dict[str, Any]) -> set[str]:
        raw=' '.join(str(slide.get(k,'')) for k in ('title','key_message','content_summary','text','intent','content_type')).lower()
        return {x.strip('.,:;!?()[]{}\"\'') for x in raw.replace('\n',' ').split() if len(x.strip())>2}

    def _similarity(self, a: dict[str, Any], b: dict[str, Any]) -> float:
        """Jaccard similarity of content tokens plus semantic content-type agreement."""
        ta,tb=self._tokens(a),self._tokens(b)
        lexical=len(ta & tb)/max(1,len(ta | tb))
        ca=str(a.get('content_type') or a.get('intent') or '').lower()
        cb=str(b.get('content_type') or b.get('intent') or '').lower()
        return min(1.0, lexical + (0.25 if ca and ca==cb else 0.0))

    def select(self, design_brief: dict[str,Any], slides: list[dict[str,Any]]|None=None, *,
               avoid_consecutive_repeat=True, variants_per_slide=2, recent_window=3,
               frequency_penalty=1.6, similarity_threshold=.62):
        brief_plan=self._validate_brief(design_brief)
        plan=slides if slides is not None else brief_plan
        if not isinstance(plan,list) or not plan: raise LayoutSelectionError('Provide a non-empty slides list or Design Brief slide_plan.')
        if isinstance(variants_per_slide,bool) or not isinstance(variants_per_slide,int) or variants_per_slide<1: raise LayoutSelectionError('variants_per_slide must be a positive integer.')
        if isinstance(recent_window,bool) or not isinstance(recent_window,int) or recent_window<1: raise LayoutSelectionError('recent_window must be a positive integer.')
        if frequency_penalty < 0 or not 0 <= similarity_threshold <= 1: raise LayoutSelectionError('Invalid diversity controls.')
        style_id=design_brief['design_decision']['primary_style'].get('style_id')
        output=[]; history=[]; counts={}; previous_slides=[]
        for idx,slide in enumerate(plan,1):
            if not isinstance(slide,dict): raise LayoutSelectionError(f'slides[{idx-1}] must be an object.')
            explicit=slide.get('preferred_layout') or slide.get('layout_id')
            if explicit:
                try: self.registry.get(explicit)
                except KeyError as e: raise LayoutSelectionError(str(e)) from e
            ranked=[]
            for layout in self.registry.list_layouts():
                base=self._score(slide,layout)
                lid=layout['layout_id']
                recent_count=sum(1 for x in history[-recent_window:] if x['layout_id']==lid)
                total_count=counts.get(lid,0)
                diversity_cost=(recent_count*frequency_penalty)+(total_count*frequency_penalty*.22)
                consecutive=bool(history and history[-1]['layout_id']==lid)
                consecutive_cost=(50.0 + frequency_penalty) if avoid_consecutive_repeat and consecutive else 0
                similarity=max((self._similarity(slide,old) for old in previous_slides[-recent_window:]),default=0.0)
                same_layout_similarity=max((self._similarity(slide,old) for old,hist in zip(previous_slides[-recent_window:],history[-recent_window:]) if hist['layout_id']==lid),default=0.0)
                similarity_cost=max(0.0,same_layout_similarity-similarity_threshold)*8.0
                # Repetition is penalized only when an alternative is reasonably content-fit.
                score=base-diversity_cost-consecutive_cost-similarity_cost
                ranked.append((score,base,layout,recent_count,total_count,consecutive,similarity))
            ranked.sort(key=lambda x:(-x[0],-x[1],x[2]['layout_id']))
            initial_candidate=ranked[0]
            raw_best=max(ranked,key=lambda x:(x[1],-len(x[2]['layout_id']),x[2]['layout_id']))
            if explicit:
                ranked.sort(key=lambda x:(0 if x[2]['layout_id']==explicit else 1,-x[0],-x[1],x[2]['layout_id']))
            chosen=ranked[0]
            # Preserve semantic fit: do not diversify when the best alternative loses more than 3 base-fit points.
            if not explicit and chosen[4] > 0:
                best_fit=max(x[1] for x in ranked)
                best_semantic=next((x for x in ranked if x[1]>=best_fit-3.0),chosen)
                if best_semantic[2]['layout_id'] != chosen[2]['layout_id'] and best_semantic[0] > chosen[0]:
                    chosen=best_semantic
            score,base,layout,recent_count,total_count,consecutive,similarity=chosen
            lid=layout['layout_id']; repeated=bool(total_count)
            reason=('Explicit layout preference.' if explicit else
                    f"{layout['name']} selected: content-fit={base:.1f}; recent-use={recent_count}; total-use={total_count}; "+
                    (f"similarity-to-recent={similarity:.2f}; repetition retained because semantic fit is stronger." if repeated and base>=max(x[1] for x in ranked)-3 else
                     f"similarity-to-recent={similarity:.2f}; diversity-aware ranking applied."))
            variants=[]
            for _,_,candidate,*_ in ranked:
                if candidate['layout_id']==lid: continue
                variants.append(candidate['layout_id'])
                if len(variants)>=variants_per_slide-1: break
            output.append({'slide_number':slide.get('slide_number',idx),'intent':slide.get('intent'),'key_message':slide.get('key_message'),
                'layout_id':lid,'layout_name':layout['name'],'selection_score':round(base,3),
                'adjusted_selection_score':round(score,3),'selection_reason':reason,
                'repetition_avoided':bool(history and history[-1]['layout_id']==raw_best[2]['layout_id'] and lid!=raw_best[2]['layout_id'] and not explicit),'repetition_retained':repeated,
                'recent_use_count':recent_count,'total_use_count_before_selection':total_count,
                'similarity_to_recent_slides':round(similarity,3),'alternative_layout_ids':variants,'primary_style_id':style_id})
            history.append({'layout_id':lid,'slide_number':slide.get('slide_number',idx)})
            counts[lid]=counts.get(lid,0)+1; previous_slides.append(slide)
        counts_out={k:v for k,v in sorted(counts.items())}
        return {'schema_version':'1.1','engine':'SLIDEFORGE Contextual Layout Selection Engine','primary_style_id':style_id,'slide_layout_map':output,
                'repetition_audit':{'consecutive_duplicate_count':sum(1 for a,b in zip(output,output[1:]) if a['layout_id']==b['layout_id']),
                    'layout_counts':counts_out,'unique_layouts':len(counts_out),'repetition_control_enabled':avoid_consecutive_repeat,
                    'recent_window':recent_window,'frequency_penalty':frequency_penalty,'similarity_threshold':similarity_threshold}}
