"""Command line interface for the DDE engine."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from .engine import DDEValidationError, build_design_brief


def main() -> int:
    parser = argparse.ArgumentParser(description="Run SLIDEFORGE AI DDE scoring.")
    parser.add_argument("input", help="Path to DDE input JSON")
    parser.add_argument("-o", "--output", help="Output Design Brief JSON path; defaults to stdout")
    args = parser.parse_args()
    try:
        payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
        brief = build_design_brief(payload)
        rendered = json.dumps(brief, ensure_ascii=False, indent=2)
        if args.output:
            Path(args.output).write_text(rendered + "\n", encoding="utf-8")
            print(f"Design Brief written to {args.output}")
        else:
            print(rendered)
        return 0
    except (OSError, json.JSONDecodeError, DDEValidationError) as exc:
        print(f"DDE ERROR: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
