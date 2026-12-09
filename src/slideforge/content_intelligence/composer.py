"""Map storyline intents to registered layout families and validate evidence-backed charts."""
from __future__ import annotations

class SlideComposer:
    LAYOUTS={'opening':'L-13','context':'L-07','chronology':'L-04','evidence':'L-06','analysis':'L-08','action':'L-11','implication':'L-05','key_points':'L-02','conclusion':'L-14'}
    def compose(self, storyline: dict, inventory: dict) -> dict:
        fact_blocks={f['block_id']:f for f in inventory['facts']}
        slides=[]
        for s in storyline['slides']:
            has_numeric=any(b in fact_blocks and fact_blocks[b]['numeric_values'] for b in s['source_block_ids'])
            chart_allowed=s['role']=='evidence' and has_numeric
            slides.append({**s,'layout_id':self.LAYOUTS.get(s['role'],'L-02'),'chart_allowed':chart_allowed,'chart_policy':'source_numeric_evidence_only' if chart_allowed else 'no_chart_without_paired_source_data','source_trace':s['source_block_ids']})
        return {'schema_version':'1.0','slides':slides,'slide_count':len(slides),'chart_slide_ids':[s['slide_id'] for s in slides if s['chart_allowed']],'all_slides_traced':all(s['source_trace'] for s in slides),'layout_registry_compatibility':'L-01..L-12 public registry retained; L-13/L-14 engine-local extensions'}
