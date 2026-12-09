"""Export the built-in layout registry as JSON."""
import argparse
from pathlib import Path
from .registry import DEFAULT_REGISTRY

def main():
    parser=argparse.ArgumentParser(description='Export SLIDEFORGE Layout Registry')
    parser.add_argument('-o','--output',default='output/layout_registry.json')
    args=parser.parse_args(); path=Path(args.output); path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(DEFAULT_REGISTRY.to_json()+'\n',encoding='utf-8')
    print(f'Exported {len(DEFAULT_REGISTRY.list_layouts())} layouts to {path}')
if __name__=='__main__': main()
