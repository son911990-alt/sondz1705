"""Build a Motion Map from JSON input."""
import argparse, json
from pathlib import Path
from .planner import MotionPlanner

def main():
    p=argparse.ArgumentParser(description="SLIDEFORGE Motion Planner")
    p.add_argument("input", help="JSON with slides and optional design_brief")
    p.add_argument("-o","--output",default="output/motion_map.json")
    a=p.parse_args(); data=json.loads(Path(a.input).read_text(encoding="utf-8"))
    result=MotionPlanner().build(data["slides"],design_brief=data.get("design_brief"),motion_profile=data.get("motion_profile"))
    out=Path(a.output); out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"Motion Map valid={result['validation']['valid']} slides={result['slide_count']} output={out}")
if __name__ == "__main__": main()
