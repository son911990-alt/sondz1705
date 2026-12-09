from __future__ import annotations
import argparse, json, logging, sys
from pathlib import Path
from .ingestion import SourceIngestionPipeline
from .extractor import SourceExtractor

def main(argv=None):
    parser=argparse.ArgumentParser(description='Ingest and audit multiple SLIDEFORGE source documents')
    parser.add_argument('files',nargs='+'); parser.add_argument('--output-dir',default='output/ingestion')
    parser.add_argument('--disable-ocr',action='store_true'); parser.add_argument('--verbose',action='store_true')
    args=parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING,format='%(asctime)s %(levelname)s %(name)s %(message)s')
    out=Path(args.output_dir); out.mkdir(parents=True,exist_ok=True)
    try: result=SourceIngestionPipeline(extractor=SourceExtractor(enable_ocr=not args.disable_ocr)).run(args.files)
    except Exception as exc:
        print(f'INGESTION FAILED: {type(exc).__name__}: {exc}',file=sys.stderr); return 2
    for key,filename in [('document_ingestion_report','DOCUMENT_INGESTION_REPORT.json'),('source_traceability_report','SOURCE_TRACEABILITY_REPORT.json'),('data_integrity_report','DATA_INTEGRITY_REPORT.json')]:
        (out/filename).write_text(json.dumps(result[key],ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f"Ingestion: {result['document_ingestion_report']['status']} | files={len(result['extraction']['documents'])} | blocks={result['extraction']['block_count']} | failures={len(result['extraction']['failures'])}")
    return 0 if result['extraction']['status']!='failed' else 2
if __name__=='__main__': raise SystemExit(main())
