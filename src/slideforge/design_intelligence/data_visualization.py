"""Evidence-safe chart recommendations; no values are ever synthesized."""
from __future__ import annotations
from typing import Any
class SmartDataVisualization:
    def recommend(self, dataset: dict[str,Any] | None, *, ordered=False, conceptual=False):
        if conceptual or not dataset:
            return {'visual':'infographic','editable':'native_shapes','reason':'Conceptual content has no numeric dataset; do not fabricate chart values.'}
        categories=dataset.get('categories') or []
        values=dataset.get('values') or []
        if not categories or len(categories)!=len(values) or not all(isinstance(v,(int,float)) for v in values):
            return {'visual':'infographic','editable':'native_shapes','reason':'Numeric categories and values are incomplete or invalid.'}
        chart_type='line' if ordered and len(categories)>2 else 'bar' if len(categories)>4 or max(values,default=0)>0 else 'column'
        return {'visual':'native_chart','chart_type':chart_type,'editable':'native_powerpoint_chart',
                'categories':list(categories),'values':list(values),'source_required':True,
                'reason':'Paired source-provided categories and numeric values support an editable native chart.'}
