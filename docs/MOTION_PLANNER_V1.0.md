# SLIDEFORGE AI – Motion Planner V1.0

## Scope
The Motion Planner consumes slide-level object metadata and an optional DDE Design Brief. It emits a deterministic Motion Map. It does **not** generate PPTX files, write PowerPoint animation XML, or execute transitions.

## Modules
- **MorphPlanner**: matches objects only when `object_id` and `object_type` persist across adjacent slides. It records source/target normalized bounds and state differences. Same ID with a changed type is explicitly rejected. No persistent compatible object means no Morph recommendation.
- **TransitionPlanner**: chooses Morph only when eligible and compatible; otherwise Fade fallback. Supports explicit Fade, Push, Cut, Morph requests. Chapter changes can use Push; Fade is the safe default. Push direction is validated. Durations are planner metadata in seconds.
- **AnimationPlanner**: validates Entrance, Emphasis and Exit events, orders events, and shifts overlapping events to keep concurrency at or below two. Default object entrances are staggered.
- **Motion Sequence**: MotionPlanner connects each slide to its predecessor and outputs one ordered Motion Map with summary counts.
- **MotionValidator**: validates structural integrity and V0–V4 labels. The generated output is always V0 and `runtime_status=not_tested`. Higher verification labels require external evidence and produce a warning; the planner never self-certifies them.

## Input
JSON object with `slides` (required), optional `design_brief`, and optional `motion_profile`. Each slide has a unique `slide_id` (or receives a deterministic generated ID), `objects`, optional `layout_id`, `intent`, `transition_preference`, `transition_direction`, and `animations`. Each object requires stable `object_id`, `object_type`, and normalized `bounds` (`x`, `y`, `w`, `h` in 0..1). Optional `state` captures content/state metadata.

When supplied, the DDE brief must contain `design_decision.primary_style`. A LayoutRegistry can be passed programmatically; a layout whose `morph_support` is `none` downgrades Morph to Fade. Registry metadata is advisory, not proof of PowerPoint capability.

## CLI
```bash
slideforge-motion examples/motion_input.json -o output/motion_map.json
# or
PYTHONPATH=src python -m slideforge.motion_planner.cli examples/motion_input.json -o output/motion_map.json
```

## Verification levels
- V0: concept/planning only (this implementation output)
- V1: XML declared
- V2: rendered and inspected
- V3: runtime verified
- V4: cross-version verified

These levels describe evidence, not animation quality. Do not promote a plan to V1–V4 without the corresponding artifact and test evidence. No PPTX Builder is included in this step.
