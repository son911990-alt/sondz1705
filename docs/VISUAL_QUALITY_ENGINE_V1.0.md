# SLIDEFORGE AI — Visual Quality & Cinematic Presentation Engine V1.0

## Scope

Step 5.1 upgrades the existing Step 5 renderer in place. DDE, Layout Registry, Layout Selection, Layout Variation, Motion Planner and Pipeline Orchestrator remain part of the same package. The deliverable is still an editable PPTX; no raster-only slide export is used as the presentation source.

## Visual design architecture

### VisualDesignEngine

`src/slideforge/visual_design/engine.py`

- Topic/style-aware theme selection: nature cinematic, editorial warm, corporate blue and minimal light.
- Shared Design Tokens: background, surfaces, ink, muted text, accents, rules and Inter/Inter Display typography.
- Headline hierarchy based on title length.
- Density analysis for text and repeated items.
- Image crop calculation using target aspect ratio and focal point.

### Slide renderer

`src/slideforge/pptx_builder/renderer.py`

The renderer implements all twelve registry IDs with distinct composition patterns:

| ID | Layout | Visual treatment |
|---|---|---|
| L-01 | Hero | Full-bleed image, darkened source asset, large title, editorial rail |
| L-02 | Split-screen | Narrative copy paired with a large cropped image |
| L-03 | Academic cards | Three-column modular card composition |
| L-04 | Timeline | Alternating milestone labels around a horizontal axis |
| L-05 | Infographic | Central concept with connected editable vector nodes |
| L-06 | Data visualization | Native editable PowerPoint chart and insight panel |
| L-07 | Image storytelling | Large photo-led canvas and caption |
| L-08 | Comparison | Parallel comparison panels and consistent point structure |
| L-09 | Quote | High-scale typographic statement |
| L-10 | Chapter divider | Split composition with image on one side and chapter title on the other |
| L-11 | Process diagram | Numbered process cards and connectors |
| L-12 | Summary | Cinematic photo background and three key takeaways |

Text, cards, diagrams, connectors, tables and charts are native editable PowerPoint objects. Images remain replaceable picture objects. Cropping uses picture crop properties rather than stretching the source image.

### Visual Asset Engine

`src/slideforge/pptx_builder/assets.py`

- Local image insertion with crop-to-fill and focal point support.
- Native editable column, bar and line charts.
- Native editable PowerPoint tables.
- Image source metadata is passed through the Unified Design Plan.
- No automatic stock-photo substitution occurs when an image is missing.
- The test deck uses images extracted from the user-provided `Du Lịch.pptx`. The supplied deck did not include independent rights/creator metadata, so external licensing status is not asserted.
- Chart values in the sample deck are explicitly synthetic and labelled illustrative, not real industry statistics.

Vector illustration in this version is built from editable PowerPoint shapes and connectors. There is no general-purpose SVG icon library, arbitrary alpha mask engine or editable multi-stop PowerPoint gradient engine yet. The cinematic photo treatment is prepared as a darkened derivative image; it is not represented as an editable gradient overlay.

## Motion compiler

`src/slideforge/pptx_builder/motion.py`

| Motion | Current implementation | Verification |
|---|---|---|
| Fade transition | Native `p:transition` + `p:fade` | V1 XML declared; LibreOffice opened deck; Microsoft PowerPoint playback not tested |
| Push transition | Native `p:transition` + `p:push` | V1 XML declared; runtime playback not tested |
| Cut transition | Native `p:transition` + `p:cut` | V1 XML declared; runtime playback not tested |
| Morph | `mc:AlternateContent`, `p159:morph option="byObject"`, Fade fallback | V1 XML declared; stable `!!deck-title` object name and planner identity are present; Microsoft PowerPoint playback not tested |
| Entrance | Native `p:timing` with staggered `p:animEffect filter="fade"` | V1 XML declared; LibreOffice opens and renders deck; Microsoft PowerPoint playback not tested |
| Zoom, pan, emphasis, exit | Not implemented in this version | Not claimed |

Morph is emitted only when the Motion Planner reports a compatible persistent object identity and the renderer confirms a corresponding object transform. The demo requests Morph only for the transition from slide 1 to slide 2. All other transitions use explicit Fade/Push/Cut decisions.

The sequence entrance compiler applies a restrained fade-in to important editable text objects. The generated timing XML is a native PowerPoint structure, but this environment has no Microsoft PowerPoint runtime. XML presence is not treated as playback proof.

## Visual QA

`src/slideforge/pptx_builder/qc.py` performs:

- PPTX open/reopen and slide-count checks.
- Canvas and out-of-bounds geometry checks.
- Heuristic text-fit warnings and very-small-font detection.
- Image and chart counts.
- Font family inventory.

After export, the sample was converted to PDF by LibreOffice Impress and every slide was rasterized to PNG. The full contact sheet and each full-resolution preview were visually inspected. The report records both structural QC and the separate rendered-preview check.

The text-fit checker is heuristic, not a PowerPoint text-layout engine. LibreOffice rendering proves that LibreOffice could open and render the file; it does not prove identical Microsoft PowerPoint rendering or animation playback.

## Reproduction

From the repository root:

```bash
PYTHONPATH=src python -m slideforge.orchestrator.cli \
  examples/visual_quality_12_slides_input.json \
  -o output/visual_quality_12_slides_plan.json \
  --log output/visual_quality_12_slides_pipeline_log.json

PYTHONPATH=src python -m slideforge.pptx_builder.cli \
  output/visual_quality_12_slides_plan.json \
  -o output/slideforge_visual_quality_12_slides.pptx \
  --report output/visual_quality_build_report.json

libreoffice --headless --convert-to pdf --outdir output/rendered \
  output/slideforge_visual_quality_12_slides.pptx
```

Run regression tests:

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Reference design review

The implementation reviewed the user-provided reference presentations, including `Nature_Cinematic_Demo.pptx`, `Hanh_trinh_giot_nuoc_Morph_Demo.pptx`, `Doanh_nghiep_nha_nuoc_18_slide_animation.pptx` and `Du Lịch.pptx`. Reusable principles included cinematic photo framing, restrained dark palettes, Inter typography, concise editorial labels, stable object naming and the PowerPoint `mc:AlternateContent` Morph fallback pattern. The new sample is an original composition and does not copy a reference slide verbatim.
