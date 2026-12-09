# SLIDEFORGE AI – Pipeline Orchestrator V1.0

## Purpose and scope

The orchestrator connects the existing DDE Engine, Layout Selection Engine, Layout Variation Engine and Motion Planner. It emits a Unified Design Plan JSON. It does **not** generate a PPTX and does not verify PowerPoint playback.

## Architecture

1. **Input Manager** (`normalize_input`): validates the envelope, trims/normalizes slide titles and text, creates stable slide IDs and slide numbers when omitted, supplies safe defaults for optional descriptive fields, and reports missing required data.
2. **Pipeline Controller** (`PipelineOrchestrator.run`): calls DDE → Layout Selection → Layout Variation → Motion Planner in order.
3. **Unified Design Plan**: combines project metadata, Design Brief, primary style, global tokens, slide structure, layout map, per-slide variations, Motion Map and cross-module validation.
4. **Error handling**: each stage logs start/success/failure; exceptions identify the failed stage and retain a partial-result snapshot. Invalid requested layout variants may fall back to `balanced` when `pipeline.enable_fallbacks` is true. The original requested variant and fallback flag remain in output. Core module failures are not silently hidden.
5. **CLI**: `slideforge-pipeline INPUT.json -o OUTPUT.json --log LOG.json`.

## Input contract

Top-level keys:
- `project`: project metadata; `title` or `dde.topic` is required.
- `dde`: complete DDE scoring payload, including all SF-01..SF-10 criterion scores.
- `slides`: non-empty array. Each slide requires a non-empty `title`; `slide_id`, `slide_number`, `intent`, `content_type`, `content_summary`, and `objects` receive deterministic defaults where possible.
- `pipeline.enable_fallbacks`: optional boolean; defaults to true.

Each motion object must satisfy the existing Motion Planner contract: unique `object_id` per slide, `object_type`, and normalized `bounds` with x/y/w/h in [0,1] and positive size within the canvas.

## Output contract

See `PIPELINE_INPUT_SCHEMA_V1.0.json` and `UNIFIED_DESIGN_PLAN_SCHEMA_V1.0.json`. The plan carries module outputs without flattening away source detail. Validation checks that slide/layout/variation counts agree, the Motion Map validates, and runtime status remains `not_tested`.

## Run

```bash
slideforge-pipeline examples/pipeline_input_8_slides.json \
  --output output/unified_design_plan_8_slides.json \
  --log output/pipeline_log_8_slides.json --verbose
```

For a source checkout without installation:

```bash
PYTHONPATH=src python -m slideforge.orchestrator.cli \
  examples/pipeline_input_8_slides.json -o output/unified_design_plan_8_slides.json
```

## Failure and fallback semantics

- Input validation fails before downstream modules run.
- A module exception records its stage and error and carries the partial results accumulated so far in `PipelineStageError.partial`. The file runner also writes a sibling `*.partial.json` artifact and the stage log before returning a failure.
- Layout variation may retry with `balanced` if fallback is enabled. This is explicit and auditable.
- DDE, selection, or motion errors fail the pipeline; the orchestrator does not fabricate successful results.
- CLI returns exit code 2 on failure.

## Verification boundaries

The sample integration run uses eight slides and executes all four planning modules. It validates data flow and JSON outputs only. Motion remains V0 / `not_tested`; PPTX Builder is not implemented in this step.
