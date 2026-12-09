"""Deterministic visual intelligence helpers for premium editable slide composition."""
from __future__ import annotations
from dataclasses import dataclass, asdict
from math import ceil

@dataclass(frozen=True)
class DesignTokens:
    background: str = '071A22'
    surface: str = '102B34'
    surface_2: str = '173943'
    ink: str = 'F3F5F0'
    muted: str = 'A8BBB9'
    accent: str = 'D8A85B'
    accent_2: str = '5BC0B2'
    line: str = '2A4B53'
    title_font: str = 'Inter Display'
    body_font: str = 'Inter'
    kicker_size: int = 9
    title_size: int = 30
    body_size: int = 16
    caption_size: int = 10
    footer_size: int = 9

    def to_dict(self): return asdict(self)

class VisualDesignEngine:
    """Select theme, establish hierarchy, adapt text sizes and image crops."""
    THEMES = {
        'nature_cinematic': DesignTokens(),
        'editorial_warm': DesignTokens(background='F2EEE5', surface='FFFFFF', surface_2='E8E1D4', ink='182B2A', muted='687875', accent='B36B43', accent_2='4F8A7B', line='D8D0C3'),
        'corporate_blue': DesignTokens(background='0B1730', surface='152746', surface_2='20395D', ink='F5F7FB', muted='AAB8CE', accent='65A9FF', accent_2='62D6C4', line='304766'),
        'minimal_light': DesignTokens(background='F5F7F8', surface='FFFFFF', surface_2='EAF0F2', ink='172B35', muted='647780', accent='D08B45', accent_2='2D8F88', line='D9E2E5'),
    }
    def choose_theme(self, topic='', style_id=None, preference=None):
        if preference in self.THEMES: return self.THEMES[preference]
        t=str(topic).lower()
        if any(x in t for x in ('thiên nhiên','nước','biển','du lịch','nature','environment')): return self.THEMES['nature_cinematic']
        if any(x in t for x in ('tài chính','doanh nghiệp','công nghệ','business','technology')): return self.THEMES['corporate_blue']
        if style_id in ('SF-05','SF-07'): return self.THEMES['editorial_warm']
        return self.THEMES['minimal_light']

    @staticmethod
    def hierarchy(slide):
        title=str(slide.get('title',''))
        body=str(slide.get('text') or slide.get('content_summary') or '')
        items=slide.get('cards') or slide.get('steps') or slide.get('takeaways') or []
        return {'headline':title,'supporting_copy':body,'visual_priority':'image' if slide.get('image_path') else ('chart' if slide.get('chart') else 'diagram' if items else 'typography')}

    @staticmethod
    def typography(slide, width_in=11.5, height_in=1.1, base=30):
        text=str(slide.get('title','')); words=len(text.split()); chars=len(text)
        size=base
        if chars>58 or words>9: size-=5
        elif chars>40 or words>6: size-=3
        if height_in<0.8: size=min(size,25)
        return max(18,size)

    @staticmethod
    def image_crop(image_size, box_ratio, focus=(.5,.5)):
        iw,ih=image_size; ir=iw/ih
        if ir>box_ratio:
            visible=box_ratio/ir; left=max(0,min(1-visible,focus[0]-visible/2)); return (left,0,left+visible,1)
        visible=ir/box_ratio; top=max(0,min(1-visible,focus[1]-visible/2)); return (0,top,1,top+visible)

    @staticmethod
    def layout_density(slide):
        body=str(slide.get('text') or slide.get('content_summary') or '')
        count=len(slide.get('cards') or slide.get('steps') or slide.get('takeaways') or [])
        words=len(body.split())
        return {'word_count':words,'item_count':count,'density':'high' if words>65 or count>5 else 'medium' if words>28 or count>3 else 'low'}
