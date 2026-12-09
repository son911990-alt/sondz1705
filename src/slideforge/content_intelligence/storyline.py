"""Goal- and evidence-driven storyline planning; no paragraph-to-slide splitting."""
from __future__ import annotations

class StorylinePlanner:
    def plan(self, inventory: dict, *, audience='unspecified', purpose='inform', title=None, min_slides=8, max_slides=20, story_beats=None):
        groups={g['type']:g['block_ids'] for g in inventory['content_groups']}
        unique=[]
        for g in inventory['content_groups']:
            for bid in g['block_ids']:
                if bid not in unique: unique.append(bid)
        # Select content-bearing intents, not one slide per paragraph.
        intents=[]
        def add(kind, message, ids, layout, role):
            ids=list(dict.fromkeys(ids))
            if ids: intents.append({'slide_id':f'S{len(intents)+1:02d}','role':role,'intent':kind,'key_message':message,'source_block_ids':ids,'layout_family':layout})
        all_ids=unique
        add('opening',title or 'Chủ đề và câu hỏi trung tâm',all_ids[:2],'full_bleed_or_editorial','opening')
        if groups.get('concept'): add('context','Đặt bối cảnh và làm rõ điều quan trọng',groups['concept'][:3],'editorial_story','context')
        if groups.get('chronology'): add('timeline','Các mốc thời gian cho thấy diễn biến',groups['chronology'],'timeline','chronology')
        if groups.get('evidence'): add('evidence','Dữ liệu nguồn cho biết điều gì đã xảy ra',groups['evidence'],'data_visualization','evidence')
        if groups.get('comparison'): add('comparison','Đặt các lựa chọn cạnh nhau để thấy khác biệt',groups['comparison'],'comparison','analysis')
        if groups.get('process'): add('process','Chuyển hiểu biết thành các bước hành động',groups['process'],'process_diagram','action')
        if groups.get('recommendation'): add('recommendation','Tổng hợp nguyên tắc hoặc khuyến nghị có căn cứ',groups['recommendation'],'infographic','implication')
        # If the source contains few groups, split by distinct evidence/meaning clusters, never invent copy.
        if len(intents)<3 and all_ids:
            add('key_points','Những ý chính được hỗ trợ trực tiếp bởi nguồn',all_ids[2:],'editorial_typography','key_points')
        add('conclusion','Kết luận chỉ từ các ý đã được nguồn hỗ trợ',all_ids[-2:],'closing_statement','conclusion')
        # Explicit story beats are a controlled override: each beat must cite existing source block IDs.
        if story_beats:
            valid={b['id'] for d in inventory.get('documents_detail',[]) for b in d.get('blocks',[])}
            # When only a compact inventory is supplied, source ids are collected from group/fact references.
            valid |= set(all_ids)
            planned=[]
            for beat in story_beats:
                refs=list(dict.fromkeys(beat.get('source_block_ids',[])))
                if not refs or any(ref not in valid for ref in refs):
                    raise ValueError(f"Story beat has missing/unknown source references: {beat.get('title','untitled')}")
                planned.append({'slide_id':f'S{len(planned)+1:02d}','role':beat.get('role','key_points'),'intent':beat.get('intent','key_points'),'key_message':beat['key_message'],'source_block_ids':refs,'layout_family':beat.get('layout_family','editorial_typography')})
            intents=planned
        # Stable dedupe; slide count based on information types, not paragraph count.
        intents=intents[:max_slides]
        return {'schema_version':'1.0','title':title or 'Presentation','audience':audience,'purpose':purpose,'story_arc':[s['role'] for s in intents],'slide_count':len(intents),'slide_count_rationale':'Số slide được quyết định bởi các nhóm thông tin độc lập có bằng chứng, không theo số đoạn văn.','slides':intents,'source_block_ids_used':sorted({x for s in intents for x in s['source_block_ids']}),'unmapped_source_block_ids':sorted(set(all_ids)-{x for s in intents for x in s['source_block_ids']}),'no_unsupported_claims':True}
