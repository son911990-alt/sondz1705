# Technical Design – Phase 02.6 / Step 1

## 1. Architecture decision

Use a dependency-free Python package with small bounded modules. The DDE engine is the first executable module. The package boundaries are created now so later modules can be added without merging scoring, layout policy, motion policy and file authoring into one script.

## 2. DDE responsibilities

- `catalog.py`: stable IDs, names, palettes, font pairs, use cases, content affinity, delivery affinity, compatible secondary styles, readability risk, anti-patterns and motion guidance transcribed from MASTER DESIGN SYSTEM V1.0.
- `engine.py`: input validation, weighted scoring, ranking, style selection, missing-data handling and Design Brief serialization.
- `cli.py`: JSON input/output adapter.

## 3. Determinism and auditability

The calculation is deterministic for the same input. Subjective criterion ratings are provided by an upstream assessment (AI or human) and stored with criterion notes. The engine does not silently manufacture those ratings. This is deliberate: semantic assessment and arithmetic should be independently inspectable.

## 4. Score calculation

Weights are fixed to the Master Design System baseline:

| Criterion | Weight |
|---|---:|
| Topic fit | 0.30 |
| Purpose fit | 0.25 |
| Audience fit | 0.20 |
| Content-shape fit | 0.15 |
| Delivery/brand fit | 0.10 |

Each input rating is 0–5. The weighted result is normalized to a 0–5 total. All ten styles are mandatory in each scorecard to prevent accidental omission or comparison of incomplete candidates.

## 5. Missing data

- `topic` is required because no meaningful style comparison can be made without a subject.
- Missing `purpose`, `audience` or `delivery_context` is accepted but recorded as an assumption and reduces confidence.
- Missing style score, criterion or invalid range is rejected with an actionable validation message.
- No content facts, numerical data or brand constraints are invented.

## 6. Selection behavior

- Explicit user style wins.
- Otherwise the maximum weighted score wins.
- If the top scores are within 0.4/5, readability risk is the deterministic tie-breaker.
- Secondary accent is opt-in, limited to one and must be explicitly compatible in the registry and within the 0.4/5 threshold.

## 7. Design Brief output

The JSON output includes project overview, ten-style scorecard, primary/secondary decision, design tokens, style guidance, narrative/slide-plan pass-through fields, image direction, motion policy, brand constraints, assumptions, risk flags and a truthful implementation status section.

## 8. Next engineering steps

1. Implement data-driven Layout Registry with the twelve canonical layouts.
2. Implement layout matching/variation validator.
3. Implement Motion Planner with pairwise slide relation input and V0–V4 evidence model.
4. Implement Pipeline Orchestrator that consumes the same Design Brief contract.
5. Add PPTX builder and visual/runtime QA as separate capabilities, only when required libraries and test environment are available.
