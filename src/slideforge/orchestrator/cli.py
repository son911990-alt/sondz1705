from __future__ import annotations
import argparse, logging, sys
from .engine import run_pipeline_file, PipelineStageError

def main(argv=None):
    parser=argparse.ArgumentParser(description="Run the complete SLIDEFORGE design-planning pipeline")
    parser.add_argument("input", help="Input JSON file")
    parser.add_argument("-o","--output",default="output/unified_design_plan.json",help="Unified Design Plan JSON output")
    parser.add_argument("--log",default="output/pipeline_log.json",help="Stage log JSON output")
    parser.add_argument("--verbose",action="store_true")
    args=parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING,format="%(asctime)s %(levelname)s %(name)s %(message)s")
    try:
        plan=run_pipeline_file(args.input,args.output,log_path=args.log)
    except (OSError, ValueError, PipelineStageError) as exc:
        print(f"SLIDEFORGE PIPELINE FAILED: {exc}",file=sys.stderr)
        if isinstance(exc, PipelineStageError): print(f"Failed stage: {exc.stage}; partial results: {getattr(exc, 'partial_output_path', 'available in API exception context')}.",file=sys.stderr)
        return 2
    print(f"Pipeline: {plan['execution']['status']} | slides={plan['project_metadata']['slide_count']} | style={plan['selected_style']['style_id']}")
    print(f"Unified Design Plan: {args.output}")
    print(f"Stage log: {args.log}")
    return 0

if __name__ == "__main__": raise SystemExit(main())
