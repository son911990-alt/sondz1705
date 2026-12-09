"""End-to-end smart story planning from raw text, without inventing source facts."""
from __future__ import annotations
from typing import Any
from slideforge.smart_content import SmartContentAnalyzer
from .layout_engine import IntelligentLayoutEngine
from .quality import DesignQualityEngine

class SmartPresentationEngine:
    def __init__(self):
        self.analyzer=SmartContentAnalyzer(); self.layouts=IntelligentLayoutEngine(); self.quality=DesignQualityEngine()

    def build_plan(self, content: str | dict[str,Any], *, title: str | None=None,
                   audience: str | None=None, purpose: str | None=None,
                   slide_count: int | None=None, asset_directory: str | None=None) -> dict[str,Any]:
        analysis=self.analyzer.analyze(content,audience=audience,purpose=purpose,title=title)
        groups=analysis['content_groups']
        entries=[]
        for group in groups:
            for item in group['items']:
                entries.append((group['type'],item))
        if not entries: entries=[('key_points',analysis['key_message'])]
        if slide_count is not None:
            if slide_count<3: raise ValueError('slide_count must be at least 3')
            # Preserve source order and content; merge adjacent paragraphs when fewer slides requested.
            while len(entries)>slide_count-2:
                a=entries.pop(); b=entries.pop(); entries.append((b[0],b[1]+'\n'+a[1]))
        slides=[{'slide_number':1,'title':analysis['topic'],'intent':'opening','content_type':'opening','text':analysis['key_message'],'full_bleed':False}]
        for i,(kind,body) in enumerate(entries,2):
            intent={'definition':'definition','evidence':'statistics','chronology':'chronology','comparison':'comparison','process':'steps','solution':'action','example':'visual_story'}.get(kind,'explanation')
            slides.append({'slide_number':i,'title':self._title(body,kind),'intent':intent,'content_type':kind,'text':body,'content_summary':body,
                           'has_chart':kind=='evidence' and analysis['evidence']['numeric_data_present'],
                           'has_process':kind=='process','has_image':kind=='example'})
        slides.append({'slide_number':len(slides)+1,'title':'Thông điệp kết luận','intent':'conclusion','content_type':'conclusion','text':analysis['key_message'],'closing':True,'minimal':True})
        if slide_count and len(slides)<slide_count:
            # Add source-grounded story beats only; no new factual claims.
            while len(slides)<slide_count:
                slides.insert(-1,{'slide_number':len(slides),'title':'Điểm cần ghi nhớ','intent':'key_message','content_type':'key_message','text':analysis['key_message'],'minimal':True})
            for i,s in enumerate(slides,1): s['slide_number']=i
        repaired_slides,repair_log=self.quality.repair(slides)
        layout=self.layouts.choose(analysis,repaired_slides)
        asset_log=[]
        if asset_directory:
            from .visual_assets import VisualAssetSelector
            selector=VisualAssetSelector(); used=[]
            for slide in layout['slides']:
                if slide.get('visual_family') in ('full_bleed_photography','asymmetric_composition','editorial'):
                    query=str(slide.get('title',''))+' '+str(slide.get('text',''))
                    asset=selector.select(query,asset_directory,used_paths=used)
                    if asset:
                        slide['image_path']=asset['path']; used.append(asset['path']); asset_log.append({'slide_number':slide['slide_number'],**asset})
        quality=self.quality.evaluate(layout['slides'])
        quality['repair_log']=repair_log
        quality['auto_repair_applied']=bool(repair_log)
        return {'engine':'SLIDEFORGE Smart Presentation Engine','analysis':analysis,'story_plan':slides,
                'layout_plan':layout,'quality_preflight':quality,'asset_selection':asset_log,
                'source_integrity':analysis['source_integrity'],
                'limitations':['Image retrieval/rights verification requires an asset provider or user-supplied assets.',
                               'Native chart generation requires explicit paired categories and numeric values.',
                               'This plan is editable design metadata; PPTX rendering is performed by the existing builder.']}

    def export_pptx(self, content: str | dict[str,Any], output_path: str, *, title: str | None=None,
                    audience: str | None=None, purpose: str | None=None, slide_count: int | None=None,
                    asset_directory: str | None=None) -> dict[str,Any]:
        """Generate an editable 16:9 PPTX from raw content using the existing renderer."""
        from pathlib import Path
        from slideforge.pptx_builder.renderer import render_plan
        from slideforge.pptx_builder.qc import inspect_pptx
        from slideforge.pptx_builder.interaction import inspect_interaction_policy
        smart=self.build_plan(content,title=title,audience=audience,purpose=purpose,
                              slide_count=slide_count,asset_directory=asset_directory)
        slides=smart['layout_plan']['slides']
        unified={
            'schema_version':'1.0','plan_type':'SLIDEFORGE Unified Design Plan',
            'project_metadata':{'title':smart['analysis']['topic'],'topic':smart['analysis']['topic'],
                                'slide_count':len(slides),'aspect_ratio':'16:9','audience':smart['analysis']['audience'],
                                'purpose':smart['analysis']['purpose']},
            'design_brief':{'design_decision':{'primary_style':{'style_id':'SF-05'}},'design_tokens':{'canvas':'16:9'}},
            'visual_theme':'nature_cinematic',
            'slide_structure':slides,
            'layout_map':{'slide_layout_map':[{'slide_number':i,'layout_id':s['layout_id']} for i,s in enumerate(slides,1)]},
            'motion_map':{'slides':[]},'asset_library':{},'asset_sources':{'source_grounded':True}
        }
        output=Path(output_path); output.parent.mkdir(parents=True,exist_ok=True)
        render=render_plan(unified,output)
        qc=inspect_pptx(output); policy=inspect_interaction_policy(output)
        if not qc.get('valid') or not policy.get('valid'):
            output.unlink(missing_ok=True)
            raise RuntimeError('Generated PPTX failed structural or click-only quality checks.')
        return {'pptx_path':str(output),'smart_plan':smart,'render':render,'qc':qc,
                'click_only_policy':policy,'runtime_playback':'NOT_TESTED_IN_MICROSOFT_POWERPOINT'}

    @staticmethod
    def _title(text: str, kind: str) -> str:
        clean=' '.join(text.split())
        if len(clean)>58:
            clean=clean[:55].rsplit(' ',1)[0]+'…'
        labels={'definition':'Khái niệm cốt lõi','evidence':'Điều dữ liệu cho thấy','chronology':'Các mốc thời gian','comparison':'Hai góc nhìn','process':'Quy trình thực hiện','solution':'Hướng hành động','example':'Ví dụ minh họa','key_points':'Những ý chính'}
        return clean if clean and len(clean.split())<=9 else labels.get(kind,'Ý chính')
