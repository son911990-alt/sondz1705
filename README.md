# SLIDEFORGE AI – Technical Implementation V1.0

**Phase 02.6 / Steps 1–2: DDE Engine + Layout Registry**

This repository contains the executable DDE and Layout Registry layers. The Layout Selection Engine consumes the DDE Design Brief; the Layout Variation Engine creates deterministic geometry variants. Motion Planner and Pipeline Orchestrator remain planned modules.

## Implemented now

- Python package structure (Python 3.10+).
- DDE scoring for all ten style IDs SF-01…SF-10.
- Master Design System V1.0 weights: Topic 30%, Purpose 25%, Audience 20%, Content-shape 15%, Delivery/brand 10%.
- Input validation for all ten styles and five criteria; each score must be numeric in [0, 5].
- Weighted score calculation, deterministic ranking, readability-risk tie-break, optional compatible secondary style, and user-requested style override.
- Structured JSON Design Brief containing scorecard, selection rationale, tokens, assumptions, confidence, risk flags and implementation status.
- Runtime registry for all 12 layouts L-01…L-12, normalized content zones, input validation, custom registration and JSON export.
- Rule-based Layout Selection Engine with DDE integration, per-slide intent mapping, alternative layouts, explicit overrides and consecutive-repeat avoidance.
- Layout Variation Engine with image-left/right, content/visual width and compact variants plus text-density adaptation.
- CLI commands and standard-library `unittest` test suite.

## Not implemented yet

- Motion Planner, Morph pair detection, animation/transition authoring and V0–V4 evidence workflow.
- Pipeline Orchestrator.
- PowerPoint file creation or PowerPoint runtime verification.

## Implementation boundary

- Layout selection is a transparent rule-based engine. It expects upstream content analysis to supply slide intent/content type and does not claim deep semantic analysis of arbitrary source files.
- Layout zone coordinates are normalized proportions; no PPTX rendering, pixel collision detection, overflow detection or visual QA is performed in this phase.
- Morph support in a layout record is a capability hint only. Morph must still be planned from object continuity and verified in PowerPoint before any runtime claim.

## Important scoring boundary

The DDE engine computes weighted scores. The five criterion ratings for each style are supplied in `style_scores` by an upstream AI assessment step or a human reviewer. The code does not claim that keyword matching can reliably understand the full semantic fit of a deck. Criterion-level notes are retained as auditable rationale. This separation keeps the arithmetic deterministic and makes subjective assessment visible rather than hiding it in an opaque heuristic.

## Requirements and dependency groups

- Python 3.10 or later.
- Runtime dependencies (installed by `pip install -e .`): `python-pptx`, `Pillow`, `pypdf`, and `lxml`.
- Test-only dependencies (installed by `pip install -e ".[test]"`): `pytest`, `python-docx`, `openpyxl`, and `reportlab`. These three document-format libraries are used by extraction tests and are not required by the core runtime.
- Release rendering additionally requires the **LibreOffice** executable (`soffice`) and `pdftoppm` from Poppler. They are system tools, not Python packages. PowerPoint runtime is not required for static rendering and is not tested by this workflow.

## Install (editable)

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -e .
# If your environment is offline but already has setuptools installed:
# python -m pip install -e . --no-build-isolation --no-deps
```

## Run tests

```bash
python -m unittest discover -s tests -v
```

## Run the DDE CLI

From the repository root:

```bash
python -m slideforge.dde.cli examples/sample_input.json -o output/design_brief.json
```

If running without installing the package, set the source path:

```bash
PYTHONPATH=src python -m slideforge.dde.cli examples/sample_input.json -o output/design_brief.json
```

Or after installation:

```bash
slideforge-dde examples/sample_input.json -o output/design_brief.json
```

## Python API

```python
from slideforge.dde import build_design_brief
import json

with open("examples/sample_input.json", encoding="utf-8") as f:
    payload = json.load(f)

brief = build_design_brief(payload)
print(brief["design_decision"]["primary_style"])
```

## Input contract

See `docs/DDE_INPUT_SCHEMA.json` and `examples/sample_input.json`.

Required:
- `topic`: non-empty string.
- `style_scores`: exactly SF-01…SF-10.
- Every style must include all five criterion scores: `topic_fit`, `purpose_fit`, `audience_fit`, `content_shape_fit`, `delivery_brand_fit`.
- Every criterion score must be a number from 0 through 5.

Optional:
- `project_title`, `purpose`, `audience`, `delivery_context`, `language`, `aspect_ratio`.
- `requested_style`: force the user's chosen primary style; DDE still returns the scorecard.
- `allow_secondary`: permit a compatible secondary accent only when the score gap is below 0.4/5.
- `notes`: per-style rationale keyed by criterion, plus `overall`.
- `brand_constraints`, `motion_profile`, `image_direction`, `narrative_plan`, `slide_plan`, `assumptions`, `risk_flags`.

Missing purpose/audience/delivery context is handled explicitly: assumptions are added and confidence is reduced. Missing topic or incomplete scorecards are validation errors.

## Score formula

`total = Σ((criterion_score / 5) × weight × 5)`

The total is expressed on a 0–5 scale. The engine retains the raw criterion score, weight, weighted contribution and rationale for every style.

## Style selection rules

1. A `requested_style` supplied by the user is preserved.
2. Otherwise the highest weighted score is primary.
3. If the top two scores differ by less than 0.4/5, the lower readability-risk style is preferred as deterministic tie-break.
4. A secondary accent is only considered when `allow_secondary=true`, the score gap is below 0.4/5 and the candidate appears in the primary style's compatible-secondary list.
5. No more than one secondary style is emitted.

## Project structure

```text
slideforge_technical_v1_0/
├── pyproject.toml
├── README.md
├── src/slideforge/
│   ├── dde/                 # implemented DDE engine, catalog, CLI
│   ├── layout_registry/     # planned; contract documented
│   ├── motion_planner/      # planned; contract documented
│   └── orchestrator/        # planned; contract documented
├── tests/                   # automated DDE tests
├── examples/                # runnable input example
└── docs/                    # technical notes and input schema
```

## Status / honesty contract

- DDE calculation, validation, style registry and JSON export are implemented and testable.
- The style criterion ratings remain an upstream assessment input, not an autonomous semantic model.
- Layout, Motion, Orchestrator and PPTX authoring are not implemented in this step.
- A generated JSON plan is not a PPTX, and V0 is not runtime verification.


## Layout Registry CLI

```bash
PYTHONPATH=src python -m slideforge.layout_registry.cli -o output/layout_registry.json
# after editable install
slideforge-layouts -o output/layout_registry.json
```

## Layout selection and variation API

```python
from slideforge.layout_registry import LayoutSelectionEngine, LayoutVariationEngine

layout_map = LayoutSelectionEngine().select(design_brief, slide_intents)
variant = LayoutVariationEngine().create(
    "L-02", variant="image_right", text_words=85, has_image=True,
    style_tokens=design_brief["design_tokens"]
)
```

See `docs/LAYOUT_REGISTRY_V1.0.md`, `examples/layout_selection_input.json`,
`output/layout_registry.json`, and `output/sample_layout_selection.json`.


## Motion Planner V1.0 (Phase 02.6 – Step 3)

Build a Motion Map from slide/object metadata:

```bash
slideforge-motion examples/motion_input.json -o output/motion_map.json
# source checkout alternative:
PYTHONPATH=src python -m slideforge.motion_planner.cli examples/motion_input.json -o output/motion_map.json
```

The planner connects stable object IDs and types across adjacent slides, chooses Fade/Push/Cut/Morph transitions with fallback, sequences animation events, and validates the Motion Map. Output remains V0 / `not_tested`: no PowerPoint file is created and no runtime animation is claimed. See `docs/MOTION_PLANNER_V1.0.md`.


## Pipeline Orchestrator V1.0 (Phase 02.6 / Step 4)

Run the full DDE → Layout Selection → Layout Variation → Motion Planner pipeline:

```bash
slideforge-pipeline examples/pipeline_input_8_slides.json -o output/unified_design_plan_8_slides.json --log output/pipeline_log_8_slides.json
```

See `docs/PIPELINE_ORCHESTRATOR_V1.0.md`, `docs/PIPELINE_INPUT_SCHEMA_V1.0.json` and `docs/UNIFIED_DESIGN_PLAN_SCHEMA_V1.0.json`. The included eight-slide sample is an integration fixture, not a rendered PowerPoint. Motion remains V0 / `not_tested`; PPTX Builder is outside this phase.


## PPTX Builder (Step 5)

Build an editable PowerPoint from a Unified Design Plan:

```bash
slideforge-pptx output/unified_design_plan_8_slides.json --output output/sample.pptx --report output/pptx_report.json
```

See `docs/PPTX_BUILDER_V1.0.md` and `docs/IMPLEMENTATION_STATUS_STEP5.md` for supported layouts, asset contracts, motion verification levels and limitations.


## Step 5.1 — Visual Quality & Cinematic Presentation Engine

The Step 5.1 upgrade adds a topic-aware Visual Design Engine, premium 12-layout renderer, crop-aware local image asset engine, native editable chart/table support, Open XML transition and entrance compiler, and structural/heuristic QA. See `docs/VISUAL_QUALITY_ENGINE_V1.0.md` and `docs/IMPLEMENTATION_STATUS_STEP5_1.md`.

A 12-slide example is provided in `examples/visual_quality_12_slides_input.json`. It uses user-provided reference images and clearly labelled illustrative chart values. Reproduce the plan and PPTX using the commands in the technical document. Microsoft PowerPoint runtime animation playback is not yet verified.

## Step 5.1 Final Acceptance Audit (2026-12-07)

- Recovered the two generated fixtures required by the existing test suite from canonical DDE and pipeline inputs.
- Regression suite: 55/55 passed after adding click-only interaction policy tests.
- PPTX Builder now emits `advClick="1"` and removes timed slide advance (`advTm`).
- Entrance Fade uses a sequential `onNext` / `onPrev` trigger sequence with no timed stagger.
- See `docs/STEP5_1_2_ACCEPTANCE_AUDIT.md`, `docs/MOTION_IMPLEMENTATION_REPORT_STEP5_1_2.md`, and `docs/VISUAL_QUALITY_REPORT_STEP5_1_2.md`.
- Microsoft PowerPoint playback is not available in this environment; Morph and click-sequence runtime remain pending. LibreOffice rendering is used only for static visual inspection.


## Step 5.4.1 — Reproducible tests and layout-decision contract

The Step 5.4.1 source archive includes the JSON fixtures used by the regression suite:
`output/sample_design_brief.json`, `output/unified_design_plan_8_slides.json`, and `output/visual_quality_12_slides_plan.json`. Tests resolve repository assets and fixture paths from the checkout; no developer-machine absolute paths are required.

### Clean environment setup

From the extracted repository root (the directory containing `pyproject.toml`):

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[test]"
python -m pytest -q
```

If the runtime dependencies and pytest are already installed, the source-checkout command avoids package installation and uses only relative package imports:

```bash
PYTHONPATH=src python -m pytest -q
```

Run the suite from the repository root. The expected baseline is the Step 5.4 suite plus Step 5.4.1 consistency checks; the test count is printed by pytest and must not be inferred from the older `unittest` discovery command (which does not collect pytest-style test functions).

### Rebuild and validate the 15-slide demo

```bash
PYTHONPATH=src python STEP5_4_DEMO_BUILD.py
```

The layout decision report is written to `output/STEP5_4_DEMO_REPORT.json`. Each slide records `visual_family`, `layout_id`, registry-derived `layout_name`, `content_type`, and a selection reason naming the chosen registry layout. The full-bleed and closing compositions use dedicated registry entries L-13 and L-14; the original L-01…L-12 definitions remain unchanged.

### Layout-decision test contract

The Step 5.4.1 tests compare the decision report with the registry and the actual rendered PPTX structure: full-bleed image bounds, native chart placement, timeline and infographic object structures, slide count, and metadata completeness. A metadata label alone is not treated as evidence that the slide design matches.

## Step 5.5 — Content-to-Slide Intelligence & Storytelling

Step 5.5 adds an evidence-first content pipeline without replacing the Step 5.3.1 stable motion/layout foundation or the Step 5.4.1 design engine:

- `slideforge.content_intelligence.SourceExtractor`: extracts text blocks from TXT, Markdown, CSV, JSON, text-based PDF, DOCX, PPTX and XLSX. Every block receives a stable source filename/block identifier.
- `ContentIntelligence`: inventories numeric/date claims, duplicate blocks, explicit missing-data placeholders, content groups and source provenance.
- `StorylinePlanner`: builds a narrative arc from information groups; optional explicit story beats are accepted only when every referenced source block exists.
- `SlideComposer`: maps story roles to the existing layout vocabulary and only permits chart recommendations when source-linked numeric evidence exists.
- `DataIntegrity`: loads structured CSV datasets, preserves units and source labels, rejects mixed units/missing provenance, and verifies chart categories/values against the source rows.

### Clean install, test, build and verification

Run from the extracted repository root (the directory containing `pyproject.toml`). The supported one-command test installation includes runtime dependencies plus all test-only libraries:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[test]"
python -m pytest -q
```

The equivalent requirements-file installation is `python -m pip install -r requirements-test.txt`. `requirements-test.txt` delegates to the same `.[test]` extra, so the dependency sets cannot drift. For runtime-only use, install `python -m pip install -e .`; this does not install pytest, python-docx, openpyxl or reportlab.

Rebuild the 15-slide editable demo and run the structural/data verifier:

```bash
python STEP5_5_DEMO_BUILD.py
python STEP5_5_VERIFY.py
```

Render the freshly built PPTX to PDF and PNG using LibreOffice and Poppler (both must be installed on the operating system):

```bash
mkdir -p output/step5_5_rendered
libreoffice --headless --convert-to pdf --outdir output/step5_5_rendered output/SLIDEFORGE_STEP5_5_CONTENT_STORYTELLING_DEMO.pptx
pdftoppm -png -r 110 output/step5_5_rendered/SLIDEFORGE_STEP5_5_CONTENT_STORYTELLING_DEMO.pdf output/step5_5_rendered/slide
```

Create the contact sheet with the included helper:

```bash
python tools/create_contact_sheet.py
```

Then rerun `python STEP5_5_VERIFY.py` so the final report binds the rendered PDF/PNGs to the SHA-256 of the exact PPTX that was built. The test suite must be run from the repository root. Do not use `unittest discover` as a substitute: pytest-style functions are not all collected by unittest.

### Data and runtime boundaries

The Step 5.5 demo dataset is explicitly synthetic and illustrative, not official tourism statistics; its charts exist to test source-to-chart integrity, units and editable native chart output. Supported document extraction is text-layer based. Scanned PDFs and embedded images require OCR/vision extraction and are not silently interpreted. Semantic paraphrase deduplication and external source authentication are not implemented. Asset licensing is not independently verified. Microsoft PowerPoint playback, Morph playback and animation playback are not verified by LibreOffice static rendering.
