from __future__ import annotations
import argparse, json, logging
from .builder import build_pptx

def main():
    p=argparse.ArgumentParser(description='Build editable PPTX from a SLIDEFORGE Unified Design Plan')
    p.add_argument('plan'); p.add_argument('-o','--output',required=True); p.add_argument('--report')
    a=p.parse_args(); logging.basicConfig(level=logging.INFO)
    result=build_pptx(a.plan,a.output,a.report); print(json.dumps(result,ensure_ascii=False,indent=2)); return 0
if __name__=='__main__': raise SystemExit(main())
