"""Deterministic layout variants adapted to content density and visual assets."""
from __future__ import annotations
from copy import deepcopy
from typing import Any
from .registry import DEFAULT_REGISTRY, LayoutRegistry

class LayoutVariationError(ValueError): pass

class LayoutVariationEngine:
    def __init__(self, registry: LayoutRegistry = DEFAULT_REGISTRY): self.registry=registry

    def create(self, layout_id: str, *, variant: str='balanced', text_words: int=60, has_image: bool=False,
               has_chart: bool=False, aspect_ratio: str='16:9', style_tokens: dict[str,Any]|None=None) -> dict[str,Any]:
        layout=self.registry.get(layout_id)
        if variant not in ('balanced','image_left','image_right','content_wide','visual_wide','compact'): raise LayoutVariationError('Unsupported variant.')
        if isinstance(text_words,bool) or not isinstance(text_words,int) or text_words<0: raise LayoutVariationError('text_words must be a non-negative integer.')
        zones=deepcopy(layout['zones'])
        # Reposition image zones without changing the layout's semantic structure.
        image_keys=[k for k,z in zones.items() if z['role'] in ('image','visual')]
        content_keys=[k for k,z in zones.items() if z['role'] in ('content','support','cards','takeaways','quote','diagram','process','timeline','chart')]
        if variant in ('image_left','image_right') and image_keys and content_keys:
            ik,ck=image_keys[0],content_keys[0]
            zones[ik]['x']=0.08 if variant=='image_left' else 0.58
            zones[ik]['w']=0.34
            zones[ck]['x']=0.48 if variant=='image_left' else 0.08
            zones[ck]['w']=0.44
        elif variant=='content_wide' and content_keys:
            z=zones[content_keys[0]]; z['w']=min(.88, z['w']+.08); z['x']=max(.06,(1-z['w'])/2)
        elif variant=='visual_wide' and image_keys:
            z=zones[image_keys[0]]; z['w']=min(.88,z['w']+.10); z['x']=max(.06,(1-z['w'])/2)
        elif variant=='compact':
            for z in zones.values():
                z['y']=min(.92,z['y']+.02); z['h']=max(.06,z['h']-.04)
        density='low' if text_words<=45 else 'medium' if text_words<=100 else 'high'
        if density=='high':
            # Allocate more area to text zones; retain all zones and stay within canvas.
            for key in content_keys:
                z=zones[key]; z['w']=min(.90,z['w']+.04); z['h']=min(.68,z['h']+.06)
                z['x']=min(z['x'],1-z['w']); z['y']=min(z['y'],1-z['h'])
            if image_keys and not has_image:
                z=zones[image_keys[0]]; z['w']=min(z['w'],.16); z['h']=min(z['h'],.20)
        elif density=='low' and has_image and image_keys:
            z=zones[image_keys[0]]; z['w']=min(.48,z['w']+.08); z['h']=min(.72,z['h']+.08)
        # Keep aspect ratio and style tokens attached for downstream renderers.
        return {'schema_version':'1.0','layout_id':layout_id,'layout_name':layout['name'],'variant':variant,
                'canvas':{'aspect_ratio':aspect_ratio,'coordinate_system':'normalized_0_to_1'},
                'content_density':density,'asset_flags':{'has_image':bool(has_image),'has_chart':bool(has_chart)},
                'zones':zones,'design_tokens':deepcopy(style_tokens or {}),
                'consistency_rules':['Preserve the same typography, palette, spacing scale and safe-area tokens across variants.',
                                     'Do not crop or shrink text below the Design Brief typography scale.',
                                     'Repositioning must not change semantic reading order.']}
