# SLIDEFORGE AI – PPTX Builder V1.0

## Scope
Converts a SLIDEFORGE Unified Design Plan JSON into an editable 16:9 `.pptx`. It uses `python-pptx` for native text, shapes, tables, charts and image placement. All 12 layout IDs (L-01…L-12) have renderer branches. Layout-specific rendering is intentionally deterministic and can be extended without changing the DDE, layout, motion-planning or orchestration packages.

## Modules
- `renderer.py`: slide canvas, design tokens, typography, 12 layout render paths, editable shapes and text.
- `assets.py`: local image insertion (contain within target box), native editable charts and tables. Image paths must be supplied in the slide data; no unrelated stock imagery is substituted.
- `motion.py`: Open XML transition compiler for Cut, Fade, Push and Morph declarations. Morph is emitted as `p14:morph` only when the plan marks continuity and the persistent `!!deck-title` object is present. This is XML-level declaration (V1), not proof of PowerPoint playback.
- `qc.py`: reopens exported PPTX with python-pptx and checks slide geometry and out-of-bounds shapes.
- `builder.py`: atomic export, output preservation on failure, QC report.

## CLI
```bash
slideforge-pptx output/unified_design_plan_8_slides.json \
  --output output/sample.pptx --report output/pptx_build_report.json
```

## Asset data contract
A slide may include:
- `image_path`: local image file. Missing files are reported as QC errors.
- `chart`: `{ "type": "column|bar|line", "categories": [...], "values": [...], "series_name": "..." }`.
- `table`: `{ "rows": [[...], [...]] }`.
- `cards`, `steps`, `components`: authored content for native diagram/card layouts.

The sample plan has no source image files and no numeric chart dataset. The renderer therefore does not fabricate images or chart values; it uses editable abstract shapes and explicitly marks the chart data as absent.

## Motion verification
- Cut/Fade/Push and Morph declarations are written to slide XML and reported as `V1_XML_DECLARED`.
- Morph uses the PowerPoint 2010 extension namespace `p14` and `option="byObject"`; the renderer tags the persistent brand object as `!!deck-title` on slides where that layout provides it.
- Entrance/Emphasis/Exit timing sequences are **not emitted** in V1.0. They remain V0/concept-only in the report rather than shipping unvalidated timing XML.
- LibreOffice successfully opened and exported the sample deck to PDF. This validates package readability/renderability in LibreOffice, not Morph or animation playback in Microsoft PowerPoint. Morph remains unverified at runtime.

## Quality control and limitations
The builder checks that the PPTX can be reopened by `python-pptx`, slide count and 16:9 dimensions, and shape bounds. It does not claim pixel-perfect font metrics or exhaustive glyph-level overflow detection. The PDF preview was rendered with LibreOffice and all eight pages were rasterized for visual inspection. A final text-overflow pass in Microsoft PowerPoint on target devices remains recommended.
