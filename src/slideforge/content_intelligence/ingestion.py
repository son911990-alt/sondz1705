"""One-call document ingestion facade for local use and future ChatGPT adapters."""
from __future__ import annotations
import logging
from pathlib import Path
from .extractor import SourceExtractor
from .analyzer import ContentIntelligence
from .data_integrity import DataIntegrity

LOGGER = logging.getLogger('slideforge.ingestion')

class SourceIngestionPipeline:
    def __init__(self, extractor=None, *, logger=None):
        self.extractor = extractor or SourceExtractor()
        self.analyzer = ContentIntelligence()
        self.data = DataIntegrity()
        self.logger = logger or LOGGER

    def run(self, paths) -> dict:
        paths = [Path(x) for x in paths]
        self.logger.info('ingestion.start files=%d', len(paths))
        extracted = self.extractor.extract_many(paths)
        inventory = self.analyzer.analyze(extracted) if extracted['documents'] else {
            'documents': [], 'block_count': 0, 'facts': [], 'duplicates': [], 'conflicts': [],
            'unit_inconsistencies': [], 'missing_data': [], 'content_groups': [],
            'provenance_complete': False, 'source_traceability': {}}
        datasets=[]
        successful_paths={d['source_path'] for d in extracted['documents']}
        for p in paths:
            if str(p) not in successful_paths: continue
            try:
                if p.suffix.lower()=='.csv':
                    import csv
                    with p.open(encoding='utf-8-sig',newline='') as f: headers=set(next(csv.reader(f),[]))
                    if self.data.REQUIRED <= headers:
                        datasets.append(self.data.load_csv(p,strict=False))
                elif p.suffix.lower()=='.xlsx':
                    from openpyxl import load_workbook
                    wb=load_workbook(p,read_only=True,data_only=False)
                    try:
                        for sheet in wb.worksheets:
                            first=next(sheet.iter_rows(min_row=1,max_row=1,values_only=True),())
                            headers={str(x).strip() for x in first if x is not None}
                            if self.data.REQUIRED <= headers:
                                datasets.append(self.data.load_xlsx(p,sheet.title,strict=False))
                    finally: wb.close()
            except Exception as exc:
                datasets.append({'file':p.name,'status':'failed','error':f'{type(exc).__name__}: {exc}'})
        report={'schema_version':'1.0','status':extracted['status'],'files':extracted['report'],
                'documents':[{'source_file':d['source_file'],'source_sha256':d['source_sha256'],'format':d['format'],
                              'status':d['status'],'extraction_method':d['extraction_method'],'block_count':d['block_count'],
                              'warnings':d['warnings'],'errors':d['errors'],'stats':d['stats']} for d in extracted['documents']],
                'failures':extracted['failures'],'total_blocks':extracted['block_count']}
        trace={'schema_version':'1.0','source_traceability':inventory.get('source_traceability',{}),'source_blocks':inventory.get('block_traceability',{}),
               'duplicate_blocks':inventory.get('duplicates',[]),'conflicting_claims':inventory.get('conflicts',[]),
               'unit_inconsistencies':inventory.get('unit_inconsistencies',[]),'provenance_complete':inventory.get('provenance_complete',False)}
        integrity={'schema_version':'1.0','datasets':datasets,'content_facts':inventory.get('facts',[]),
                   'missing_data':inventory.get('missing_data',[]),'synthetic_or_illustrative_claims':[f for f in inventory.get('facts',[]) if f.get('evidence_class')=='illustrative']}
        result={'extraction':extracted,'inventory':inventory,'document_ingestion_report':report,
                'source_traceability_report':trace,'data_integrity_report':integrity}
        self.logger.info('ingestion.complete status=%s files=%d blocks=%d failures=%d', extracted['status'],len(extracted['documents']),extracted['block_count'],len(extracted['failures']))
        return result
