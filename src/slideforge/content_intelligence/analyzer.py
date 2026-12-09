"""Evidence-first content inventory, deduplication, conflict and missing-data analysis."""
from __future__ import annotations
import re
from collections import defaultdict

NUM = re.compile(r'(?<![\w.])[-+]?\d+(?:[.,]\d+)?\s*(?:%|triệu|tỷ|nghìn|million|billion|thousand|thousands)?', re.I)
DATE = re.compile(r'\b(?:19|20)\d{2}(?:\s*[-–—/]\s*(?:19|20)?\d{2})?\b')
UNIT = re.compile(r'(?i)(%|percent|phần trăm|triệu|tỷ|nghìn|million|billion|thousand|thousands|km²|km2|ha|kg|tấn|tonnes?|USD|VND|đồng)')

def _norm(s): return re.sub(r'[^\w\d]+',' ',s.lower(),flags=re.UNICODE).strip()

class ContentIntelligence:
    def analyze(self, extracted: dict) -> dict:
        blocks=[b for d in extracted['documents'] for b in d['blocks']]
        seen={}; duplicates=[]; facts=[]; missing=[]; conflicts=[]
        for b in blocks:
            key=_norm(b['text'])
            if key in seen: duplicates.append({'block_id':b['id'],'duplicate_of':seen[key]})
            else: seen[key]=b['id']
            nums=[m.group(0).strip() for m in NUM.finditer(b['text'])]
            dates=DATE.findall(b['text'])
            if nums or dates:
                facts.append({'id':f"F{len(facts)+1:03d}",'block_id':b['id'],'source_id':b.get('source_id',b['id']),'source_file':b['source_file'],'locator':b.get('locator'),'text':b['text'],'numeric_values':nums,'dates':dates,'unit_tokens':sorted(set(UNIT.findall(b['text']))),'kind':'numeric_or_chronological_claim','evidence_class':'illustrative' if re.search(r'synthetic|illustrative|ví dụ minh họa',b['text'],re.I) else 'source_fact'})
            if re.search(r'\b(?:TBD|TODO|[?]{2,}|chưa rõ|chưa xác định|unknown)\b',b['text'],re.I):
                missing.append({'block_id':b['id'],'text':b['text'],'reason':'explicit_placeholder_or_unknown'})
        # Detect contradictory values only when same normalized subject and unit are explicitly repeated.
        by_subject=defaultdict(list); by_subject_units=defaultdict(list)
        for f in facts:
            subject=re.sub(NUM,'#',_norm(f['text']))
            vals=tuple(f['numeric_values'])
            by_subject[(subject,tuple(f['dates']))].append((f['block_id'],vals,f['text']))
            unit_subject = _norm(UNIT.sub(' ', NUM.sub('#', f['text'])))
            if f['unit_tokens']:
                by_subject_units[unit_subject].append({'block_id':f['block_id'],'units':f['unit_tokens'],'text':f['text']})
        for (subject, date_context), items in by_subject.items():
            if len(items)>1 and len({x[1] for x in items})>1:
                conflicts.append({'subject_pattern':subject,'date_context':list(date_context),'items':[{'block_id':x[0],'values':list(x[1]),'text':x[2]} for x in items]})
        unit_inconsistencies=[{'subject_pattern':k,'items':v} for k,v in by_subject_units.items() if len(v)>1 and len({tuple(x['units']) for x in v})>1]
        paragraphs=[b for b in blocks if b['id'] not in {d['block_id'] for d in duplicates}]
        return {'schema_version':'1.0','documents':extracted['source_files'],'block_count':len(blocks),'unique_block_count':len(paragraphs),'facts':facts,'duplicates':duplicates,'conflicts':conflicts,'unit_inconsistencies':unit_inconsistencies,'missing_data':missing,'content_groups':self._groups(paragraphs),'provenance_complete':all(b.get('source_file') and b.get('id') and b.get('source_id',b.get('id')) and b.get('locator') for b in blocks),'no_synthetic_facts':not any(f['evidence_class']=='illustrative' for f in facts), 'source_traceability':{f['id']:{'source_id':f['source_id'],'block_id':f['block_id'],'source_file':f['source_file'],'locator':f['locator']} for f in facts}, 'block_traceability':{b.get('source_id',b['id']):{'block_id':b['id'],'source_file':b['source_file'],'locator':b.get('locator'),'kind':b.get('kind'),'text_sha256':__import__('hashlib').sha256(b['text'].encode('utf-8')).hexdigest()} for b in blocks}, 'classification_policy':'Source facts and illustrative examples are explicitly distinguished; model inferences are not represented as source facts.'}

    def _groups(self, blocks):
        rules={'evidence':('triệu','tỷ','%','số liệu','thống kê','lượt','data'),'chronology':('năm','giai đoạn','mốc','2019','2020','2021','2022','2023','2024'),'process':('bước','quy trình','đầu tiên','tiếp theo','cuối cùng'),'comparison':('so sánh','khác nhau','trong khi','ngược lại'),'recommendation':('cần','nên','giải pháp','khuyến nghị','ưu tiên'),'concept':('là','khái niệm','giá trị','văn hóa','cảnh quan')}
        out=[]
        for name,terms in rules.items():
            matched=[b['id'] for b in blocks if any(t in b['text'].lower() for t in terms)]
            if matched: out.append({'type':name,'block_ids':matched})
        assigned={bid for group in out for bid in group['block_ids']}
        remainder=[b['id'] for b in blocks if b['id'] not in assigned]
        if remainder: out.append({'type':'key_points','block_ids':remainder})
        return out
