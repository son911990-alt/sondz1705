"""PPTX build/export orchestration."""
from __future__ import annotations
import json, logging, os, tempfile
from pathlib import Path
from .renderer import render_plan
from .qc import inspect_pptx

LOG=logging.getLogger('slideforge.pptx')

def build_pptx(plan_path, output_path, report_path=None):
    plan_path=Path(plan_path); output=Path(output_path)
    plan=json.loads(plan_path.read_text(encoding='utf-8'))
    plan['_base_dir']=str(plan_path.parent)
    output.parent.mkdir(parents=True,exist_ok=True)
    tmp=output.with_name(output.stem+'.tmp.pptx')
    try:
        result=render_plan(plan,tmp)
        qc=inspect_pptx(tmp)
        if not qc['valid']: raise RuntimeError(f'PPTX structural QC failed: {qc["errors"]}')
        os.replace(tmp,output)
        result['pptx_path']=str(output)
        result['qc']=inspect_pptx(output); result['export_status']='success'
    except Exception:
        if tmp.exists(): tmp.unlink()
        LOG.exception('PPTX build failed; previous output preserved')
        raise
    if report_path:
        Path(report_path).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    return result
