"""Pre-export design quality scoring and repair recommendations."""
from __future__ import annotations
from typing import Any

class DesignQualityEngine:
    WEIGHTS={'layout_balance':.15,'typography':.15,'contrast':.12,'whitespace':.10,'color_consistency':.10,
             'readability':.15,'image_quality':.10,'layout_variety':.08,'content_fit':.05}
    def repair(self, slides: list[dict[str,Any]], *, max_words=75):
        """Apply conservative metadata repairs while preserving every source word."""
        import re
        repaired=[]; log=[]
        for index, original in enumerate(slides,1):
            slide=dict(original)
            if slide.get('chart') and not (slide['chart'].get('categories') and slide['chart'].get('values') and len(slide['chart'].get('categories'))==len(slide['chart'].get('values'))):
                slide['chart']=None; slide['visual_family']='infographic'; slide['content_type']='conceptual'
                log.append({'slide':index,'repair':'chart_to_conceptual_infographic','reason':'No complete paired numeric dataset; values were not fabricated.'})
            if slide.get('requires_image') and not slide.get('image_path'):
                slide['requires_image']=False; slide['visual_family']='editorial'; slide['content_type']='editorial'
                log.append({'slide':index,'repair':'image_layout_fallback','reason':'No relevant supplied image; switched to an editorial layout.'})
            body=str(slide.get('text') or slide.get('content_summary') or '')
            words=body.split()
            if len(words)>max_words:
                sentences=[x.strip() for x in re.split(r'(?<=[.!?])\s+',body) if x.strip()] or [body]
                chunks=[]; current=[]
                for sentence in sentences:
                    if current and len((' '.join(current)+' '+sentence).split())>max_words:
                        chunks.append(' '.join(current)); current=[sentence]
                    else: current.append(sentence)
                if current: chunks.append(' '.join(current))
                if len(chunks)>1:
                    for part_no,chunk in enumerate(chunks,1):
                        piece=dict(slide); piece['text']=chunk; piece['content_summary']=chunk
                        piece['title']=slide.get('title','') if part_no==1 else f"{slide.get('title','Nội dung')} · tiếp {part_no}"
                        piece['split_from_slide']=index; piece['split_part']=part_no
                        repaired.append(piece)
                    log.append({'slide':index,'repair':'split_dense_copy','created_slides':len(chunks),'source_words_preserved':len(words)})
                    continue
            repaired.append(slide)
        for i,s in enumerate(repaired,1): s.setdefault('slide_number',i)
        return repaired,log

    def evaluate(self, slides: list[dict[str,Any]]) -> dict[str,Any]:
        if not slides: raise ValueError('slides must not be empty')
        layouts=[s.get('layout_id') for s in slides]
        variety=len(set(layouts))/max(1,len(layouts))
        scores=[]; repairs=[]
        for i,s in enumerate(slides,1):
            words=len(str(s.get('text') or s.get('content_summary') or '').split())
            image=bool(s.get('image_path'))
            chart=bool(s.get('chart') or s.get('data'))
            metrics={
                'layout_balance': 90 if s.get('layout_id') else 65,
                'typography': 90 if len(str(s.get('title','')))<=60 else 78,
                'contrast': 88 if s.get('theme') else 80,
                'whitespace': 90 if words<65 else 72,
                'color_consistency': 90,
                'readability': 92 if words<75 else 70,
                'image_quality': 90 if image else (85 if not s.get('requires_image') else 45),
                'layout_variety': round(65+35*variety),
                'content_fit': 92 if (chart and s.get('visual_family')=='data_visualization') or (image and s.get('visual_family') in ('full_bleed_photography','asymmetric_composition')) else 84,
            }
            score=round(sum(metrics[k]*w for k,w in self.WEIGHTS.items()),1)
            if words>85: repairs.append({'slide':i,'issue':'dense_copy','repair':'Split content or reduce supporting copy; preserve source claims.'})
            if s.get('requires_image') and not image: repairs.append({'slide':i,'issue':'missing_relevant_image','repair':'Use a relevant sourced image or switch to a non-image layout.'})
            chart=s.get('chart')
            chart_valid=bool(chart and chart.get('categories') and chart.get('values') and len(chart.get('categories'))==len(chart.get('values')) and all(isinstance(v,(int,float)) for v in chart.get('values',[])))
            if chart and not chart_valid: repairs.append({'slide':i,'issue':'chart_without_data','repair':'Do not fabricate values; render a conceptual diagram instead.'})
            scores.append({'slide':i,'score':score,'metrics':metrics})
        overall=round(sum(x['score'] for x in scores)/len(scores),1)
        return {'engine':'SLIDEFORGE Design Quality Engine','overall_score':overall,'grade':'A' if overall>=90 else 'B' if overall>=80 else 'C',
                'layout_diversity_ratio':round(variety,3),'consecutive_layout_repeats':sum(a==b for a,b in zip(layouts,layouts[1:])),
                'slide_scores':scores,'repairs_required':repairs,'auto_repair_applied':False,
                'note':'Heuristic preflight only. Render inspection is separately required; scores are not objective human design ratings.'}
