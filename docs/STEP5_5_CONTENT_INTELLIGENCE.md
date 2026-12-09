# SLIDEFORGE AI — Step 5.5 Content-to-Slide Intelligence

## Added modules

| Module | Responsibility | Integrity contract |
|---|---|---|
| `content_intelligence/extractor.py` | TXT, MD, CSV, JSON, PDF text layer, DOCX, PPTX and XLSX extraction | Stable block IDs; unsupported types fail closed |
| `content_intelligence/analyzer.py` | Content inventory, numeric/date evidence, duplicate and explicit placeholder detection, contradiction candidates | Facts retain source block IDs; no synthetic facts |
| `content_intelligence/storyline.py` | Narrative sequence from information groups and optional explicit story beats | Story beats must cite existing source block IDs |
| `content_intelligence/composer.py` | Intent-to-layout mapping and chart eligibility | Charts require source-linked numeric evidence |
| `content_intelligence/data_integrity.py` | Structured CSV validation and chart payload matching | Units and source labels retained; missing provenance/mixed units rejected |

## Demo source corpus

- `examples/step5_5_demo/narrative_source.md`: 18 source blocks of editorial/context/process content.
- `examples/step5_5_demo/visitor_data.csv`: 9 numeric rows in three datasets, with units, years and source-status labels.
- The numeric values are synthetic illustrative values inherited from the Step 5.4.1 sample, not verified official statistics. The deck labels them accordingly.
- Five supplied visual assets are inventoried with hashes, dimensions and unverified rights status.

## Demo pipeline result

- 15 slides, 161 editable shapes, 3 native editable PowerPoint charts, 9 picture objects.
- 15/15 slides have editable source-trace footer references and a slide-by-slide audit mapping to source block IDs.
- Three chart payloads match their CSV categories, values and units exactly.
- The comparison slide is explicitly qualitative, not survey data.
- Conceptual information is represented as native shapes, not fabricated numeric charts.
- Click-only policy valid; no timed advancement; no audio/video autoplay.
- 3 Morph declarations and 10 animation effect nodes found in package XML. PowerPoint runtime playback is not tested.

## Extraction limitations

- PDF support extracts selectable text only; scanned pages are not OCR'd.
- PPTX/DOCX extraction collects text runs. Embedded image understanding/OCR is not part of this module.
- XLSX extraction resolves shared strings and inline strings from worksheet XML; formula recalculation is not performed.
- Contradiction detection is conservative and flags repeated normalized claim patterns with differing numeric tuples; it is not a semantic fact-checker.
- Duplicate detection is exact after normalization, not semantic paraphrase detection.
- No external fact-checking is performed. A source label is preserved as supplied, not independently authenticated.

## Compatibility

Step 5.5 is additive. Existing Step 5.3.1 stable motion code, Step 5.4.1 Smart Design modules, public layout registry IDs L-01…L-12 and the L-13/L-14 engine-local extensions are retained. The original 98 tests remain in place; Step 5.5 adds tests for extraction, provenance, analysis, storyline, layout mapping and data integrity.
