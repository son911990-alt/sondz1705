# SLIDEFORGE AI – Layout Registry V1.0

## Scope

Phase 02.6 Step 2 implements a runtime layout catalogue, selection engine and variation engine. It does **not** create PPTX files and does not claim to render or validate PowerPoint slides.

## Canonical layouts

| ID | Layout | Main use | Images | Charts | Morph support |
|---|---|---|---|---|---|
| L-01 | Hero slide | Opening / one big idea | Optional | None | Strong |
| L-02 | Split-screen | Definition / explanation | Optional | Optional | Strong |
| L-03 | Academic cards | Classification / roles | Optional | Optional | Medium |
| L-04 | Timeline | Chronology / biography | Optional | Optional | Strong |
| L-05 | Infographic | Structure / relationships | Strong | Strong | Strong |
| L-06 | Data visualization | Quantitative data / trends | Strong | Optional | Medium |
| L-07 | Image storytelling | Photo / archival narrative | Strong | Optional | Strong |
| L-08 | Comparison | Two or three options | Optional | Optional | Strong |
| L-09 | Quote | Quote / key message | Optional | None | Medium |
| L-10 | Chapter divider | Section transition | Optional | None | Strong |
| L-11 | Process diagram | Steps / workflow | Strong | Strong | Strong |
| L-12 | Summary slide | Conclusion / action | Optional | Optional | Strong |

Each registry record includes purpose, component structure, normalized content zones, usage conditions, content affinities, visual support and Morph guidance. Morph support is a capability hint, not proof of Morph implementation. A Morph candidate still requires persistent object identity between slides and must retain Fade/Cut fallback.

## Coordinates and safe area

Every zone uses normalized `x`, `y`, `w`, `h` coordinates in the 0..1 range relative to the full slide canvas. These are layout proportions, not absolute PowerPoint units. The downstream renderer must apply the Design Brief's 16:9 canvas, 5–7% safe area, 12-column grid and spacing tokens. The registry validates bounds but does not perform pixel-level collision detection or visual QA.

## Runtime modules

- `LayoutRegistry`: register, retrieve, list, validate and JSON export. New custom IDs are supported; duplicate IDs require `replace=True`.
- `LayoutSelectionEngine`: consumes a DDE Design Brief and per-slide intents. It uses the canonical mapping table from DESIGN INTELLIGENCE IMPLEMENTATION V1.0, content-shape signals and optional explicit preferences. Consecutive repeated layouts are replaced with the next ranked candidate unless explicitly requested. Alternatives are returned for each slide.
- `LayoutVariationEngine`: produces deterministic variants (`balanced`, `image_left`, `image_right`, `content_wide`, `visual_wide`, `compact`), adapts zone proportions to text density and keeps design tokens attached for consistency.

Selection is intentionally rule-based and transparent. It does not claim semantic understanding of arbitrary source files. Upstream content analysis should populate `intent`, `content_type`, `key_message`, `text`/`content_summary`, and asset flags such as `has_image`, `has_chart`, `has_process`.

## Input contract

```json
{
  "design_brief": {
    "design_decision": {"primary_style": {"style_id": "SF-02"}},
    "slide_plan": []
  },
  "slides": [
    {"slide_number": 1, "intent": "definition", "content_type": "definition", "key_message": "Explain the concept", "text": "Short definition and explanation"}
  ]
}
```

A valid DDE brief must contain `design_decision.primary_style`. The selection engine uses `design_brief.slide_plan` when `slides` is not separately supplied.

## Example usage

```python
from slideforge.dde.engine import build_design_brief
from slideforge.layout_registry import LayoutSelectionEngine, LayoutVariationEngine

brief = build_design_brief(dde_input)  # DDE V1.0 remains the source of style decision
layout_map = LayoutSelectionEngine().select(brief, slide_intents)
variant = LayoutVariationEngine().create(
    "L-02", variant="image_right", text_words=85,
    has_image=True, style_tokens=brief["design_tokens"]
)
```

## Commands

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
PYTHONPATH=src python -m slideforge.layout_registry.cli -o output/layout_registry.json
PYTHONPATH=src python -m slideforge.dde.cli examples/sample_input.json -o output/sample_design_brief.json
```

## Verification boundary

Automated tests verify registry completeness, validation, lookup, JSON export, selection mapping, repeat avoidance, explicit overrides and variation transformations. They do not verify rendered slide appearance, text overflow, native chart quality, Morph runtime behavior or PowerPoint compatibility. Those remain future QA/PPTX Builder tasks.
