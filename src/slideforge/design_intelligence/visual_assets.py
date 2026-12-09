"""Conservative semantic asset ranking for user-provided image libraries."""
from __future__ import annotations
from pathlib import Path
from PIL import Image, ImageFilter
import statistics
import re
import unicodedata

TAGS={
 'ha_long_bay':{'vịnh','biển','cảnh quan','thiên nhiên','du lịch','landscape','bay'},
 'cultural_house':{'văn hóa','kiến trúc','cộng đồng','di sản','nhà rông','culture','heritage'},
 'cultural_gathering':{'văn hóa','cộng đồng','lễ hội','con người','culture','community'},
 'vietnam_cuisine':{'ẩm thực','món ăn','đồ ăn','cuisine','food'},
}
def _normalize(value: str) -> str:
    value=unicodedata.normalize('NFKD',str(value).lower())
    value=''.join(ch for ch in value if not unicodedata.combining(ch))
    return re.sub(r'[^a-z0-9]+',' ',value).strip()


class VisualAssetSelector:
    def select(self, query: str, asset_directory: str | Path, *, used_paths=(), min_pixels=300_000, min_sharpness=180.0):
        root=Path(asset_directory); used={str(Path(p).resolve()) for p in used_paths}; q=set(_normalize(query).split())
        candidates=[]
        for p in root.iterdir() if root.exists() else []:
            if p.suffix.lower() not in {'.png','.jpg','.jpeg','.webp'}: continue
            try:
                with Image.open(p) as im:
                    width,height=im.size
                    thumb=im.convert('L').resize((256,max(3,round(256*height/max(width,1))))).filter(ImageFilter.Kernel((3,3),[-1,-1,-1,-1,8,-1,-1,-1,-1],scale=1))
                    if thumb.width>2 and thumb.height>2: thumb=thumb.crop((1,1,thumb.width-1,thumb.height-1))
                    sharpness=statistics.pvariance(list(thumb.get_flattened_data())) if thumb.width and thumb.height else 0.0
            except Exception: continue
            stem=_normalize(p.stem.replace('_',' ')); tokens=set(stem.split())
            tags=set()
            for key,values in TAGS.items():
                if _normalize(key).replace(' ','') in _normalize(p.stem).replace(' ',''):
                    for value in values: tags |= set(_normalize(value).split())
            overlap=len(q & (tokens|tags)); quality=min(1.0,(width*height)/1_500_000)
            if sharpness < min_sharpness: continue
            if width*height < min_pixels: continue
            resolved=str(p.resolve()); duplicate=resolved in used
            score=overlap*10 + quality*2 + min(2.0,sharpness/1500) - (100 if duplicate else 0)
            candidates.append((score,p,width,height,overlap,duplicate,sharpness))
        if not candidates: return None
        candidates.sort(key=lambda x:(-x[0],-x[2]*x[3],x[1].name))
        score,p,w,h,overlap,duplicate,sharpness=candidates[0]
        if overlap==0 or duplicate: return None
        return {'path':str(p),'score':round(score,2),'resolution':[w,h],
                'semantic_matches':overlap,'semantic_tokens':sorted(q & (tokens|tags)),'edge_variance':round(sharpness,1),
                'asset_name':p.name,'provenance':'user_supplied_asset_directory',
                'reason':'Best semantic match among supplied assets; semantic overlap is primary, resolution and sharpness are quality filters/tie-breakers.'}

    def select_many(self, queries: list[str], asset_directory: str | Path):
        used=[]; result=[]
        for query in queries:
            item=self.select(query,asset_directory,used_paths=used)
            result.append({'query':query,'asset':item})
            if item: used.append(item['path'])
        return result
