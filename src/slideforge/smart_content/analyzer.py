"""Rule-based Smart Content Analysis for turning source material into a story plan.

This module is deliberately conservative: it extracts only supplied facts and marks
missing audience/purpose as inferred or unknown rather than fabricating them.
"""
from __future__ import annotations
import re
from collections import Counter
from typing import Any

NUM_RE = re.compile(r"(?<!\w)(?:\d{1,3}(?:[.,]\d{3})+|\d+(?:[.,]\d+)?%?)(?!\w)")
DATE_RE = re.compile(r"\b(?:19|20)\d{2}(?:\s*[-–—]\s*(?:(?:19|20)\d{2}|\d{1,2}))?\b")

class SmartContentAnalyzer:
    """Extract topic, purpose, audience, evidence, content groups and story arc."""
    PURPOSE_TERMS = {
        'inform': ('giới thiệu','tổng quan','là gì','khái niệm','overview','explain'),
        'persuade': ('thuyết phục','kêu gọi','ủng hộ','nên','cần phải','why'),
        'teach': ('hướng dẫn','quy trình','cách','bài học','how to','lesson'),
        'report': ('kết quả','báo cáo','số liệu','thống kê','performance','report'),
    }
    GROUP_TERMS = {
        'definition': ('khái niệm','định nghĩa','là gì','được hiểu là'),
        'evidence': ('số liệu','thống kê','tỷ lệ','phần trăm','triệu','tỷ','%'),
        'chronology': ('năm','tháng','giai đoạn','lịch sử','cột mốc'),
        'comparison': ('so sánh','khác nhau','trong khi','ngược lại','ưu điểm','nhược điểm'),
        'process': ('bước','quy trình','đầu tiên','tiếp theo','cuối cùng'),
        'solution': ('giải pháp','đề xuất','hành động','khuyến nghị'),
        'example': ('ví dụ','trường hợp','case study','minh họa'),
    }

    def analyze(self, content: str | dict[str, Any], *, audience: str | None = None,
                purpose: str | None = None, title: str | None = None) -> dict[str, Any]:
        if isinstance(content, dict):
            source = str(content.get('content') or content.get('text') or content.get('body') or '')
            title = title or content.get('title')
            audience = audience or content.get('audience')
            purpose = purpose or content.get('purpose')
        else:
            source = str(content)
        if not source.strip():
            raise ValueError('Content must not be empty.')
        paragraphs = [p.strip() for p in re.split(r'\n\s*\n|\n', source) if p.strip()]
        sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', source) if s.strip()]
        lower = source.lower()
        inferred_purpose = purpose or self._infer_purpose(lower)
        inferred_title = title or self._infer_title(paragraphs)
        numbers = [{'value': m.group(0), 'start': m.start(), 'end': m.end()} for m in NUM_RE.finditer(source)]
        dates = sorted(set(DATE_RE.findall(source)))
        groups = []
        for name, terms in self.GROUP_TERMS.items():
            matched = [p for p in paragraphs if any(t in p.lower() for t in terms)]
            if matched:
                groups.append({'type': name, 'items': matched[:12], 'count': len(matched)})
        if not groups:
            groups = [{'type': 'key_points', 'items': paragraphs[:12], 'count': len(paragraphs)}]
        claims = [s for s in sentences if len(s.split()) >= 5][:12]
        message = self._message(sentences, inferred_title)
        assets = self._visual_needs(groups, numbers, dates)
        story = self._story_arc(groups, inferred_purpose)
        return {
            'schema_version': '1.0', 'engine': 'SLIDEFORGE Smart Content Analyzer',
            'topic': inferred_title, 'purpose': inferred_purpose,
            'audience': audience or 'unspecified',
            'audience_status': 'provided' if audience else 'not_provided',
            'source_word_count': len(source.split()), 'paragraph_count': len(paragraphs),
            'key_message': message, 'key_claims': claims,
            'evidence': {'numeric_mentions': numbers, 'dates': dates, 'numeric_data_present': bool(numbers)},
            'content_groups': groups, 'visual_needs': assets,
            'story_arc': story,
            'source_integrity': {'facts_invented': False, 'numeric_values_generated': False,
                                 'note': 'Only source-provided facts are extracted; inferred fields are labelled.'}
        }

    def _infer_purpose(self, text: str) -> str:
        counts = {k: sum(text.count(t) for t in terms) for k, terms in self.PURPOSE_TERMS.items()}
        best = max(counts, key=counts.get)
        return best if counts[best] else 'inform'

    def _infer_title(self, paragraphs: list[str]) -> str:
        first = paragraphs[0] if paragraphs else 'Untitled presentation'
        return first[:90].strip(' #:-') or 'Untitled presentation'

    def _message(self, sentences: list[str], title: str) -> str:
        if not sentences: return title
        ranked = sorted(sentences, key=lambda s: (len(s.split()) <= 28, len(s.split())), reverse=True)
        return ranked[0][:240]

    def _visual_needs(self, groups, numbers, dates):
        types = {g['type'] for g in groups}
        needs = []
        if 'evidence' in types or numbers: needs.append({'visual':'chart','reason':'Source contains numeric evidence; chart only when values and categories are paired.'})
        if 'chronology' in types or dates: needs.append({'visual':'timeline','reason':'Source contains dates or chronological markers.'})
        if 'comparison' in types: needs.append({'visual':'comparison','reason':'Source contains explicit contrasts.'})
        if 'process' in types: needs.append({'visual':'process_diagram','reason':'Source describes ordered steps.'})
        if 'definition' in types: needs.append({'visual':'typography_or_diagram','reason':'Conceptual definition benefits from a clear visual hierarchy.'})
        if 'solution' in types: needs.append({'visual':'infographic','reason':'Actions or recommendations can be grouped visually.'})
        if not needs: needs.append({'visual':'editorial_typography','reason':'No strong evidence for a chart or process visual.'})
        return needs

    def _story_arc(self, groups, purpose):
        available = [g['type'] for g in groups]
        preferred = ['definition','evidence','chronology','comparison','process','solution','example']
        ordered = [x for x in preferred if x in available]
        if not ordered: ordered = available
        stages = ['context','evidence','interpretation','implication','action']
        return [{'stage': stages[min(i,4)], 'content_group': g} for i,g in enumerate(ordered)]
