# SLIDEFORGE AI — Step 5.7 Production Quality & Real-World Document Handling

## Baseline and compatibility

Step 5.7 is an additive release built from the Step 5.6.1 source archive. It preserves the original 140-test regression suite and adds real-world ingestion tests. Existing design, layout, renderer, click-only and motion modules remain in place. Stable release folders are not modified by the build scripts.

## Ingestion architecture

`SourceExtractor` is the bounded format adapter. It emits ordered blocks with `kind`, `locator`, legacy `id`, deterministic `source_id`, file SHA-256, and per-file status/warnings/errors. `extract_many` isolates file failures so one corrupt file does not discard successful documents.

Supported inputs: TXT, Markdown, CSV, JSON, PDF, DOCX, PPTX, XLSX, PNG, JPEG, TIFF, BMP and WebP.

- DOCX: paragraph and table order, heading styles/levels, list paragraphs and table row positions.
- PPTX: slide/shape order, paragraphs, tables, chart series/categories/values and embedded image metadata.
- XLSX: worksheet order, rows, formulas plus cached values where available, and table names/ranges. Read-only row iteration is used for bounded memory; OOXML relationships are inspected for table metadata.
- PDF: page-level text extraction. Pages without text are explicitly detected and sent to OCR only when PyMuPDF, pytesseract and the Tesseract binary are available.
- Images: dimensions/mode are recorded; OCR is attempted only when available.
- CSV: delimiter sniffing, original row order, blank-cell preservation and inconsistent-width warnings.

The OCR system dependency is Tesseract. Python OCR dependencies are optional: `pip install -e '.[ocr]'`. Without OCR, image/PDF text is reported as unread, never represented as successfully extracted.

## Limits and recovery

Default limits: 100 MiB per input, 500 MiB expanded OOXML package, 20,000 OOXML members, 250,000 CSV/XLSX rows or extracted blocks, 2,000 PDF pages. OCR calls have a bounded timeout. A single-file `extract` fails closed with a typed message; `extract_many` records a failure and continues. Empty, partial, successful and failed states are explicit.

## Traceability and integrity

Source identity is deterministic from the input file SHA-256, locator and block ordinal. Every extracted block has a locator such as `page:3`, `slide:2:shape:4`, `sheet:Summary:row:12`, `table:1:row:2` or `paragraph:7`. Numeric facts and all blocks have trace maps. Exact duplicates, repeated numeric claims with different values, unit inconsistencies, explicit unknown/TBD markers and illustrative claims are reported. No conflicting value is silently selected.

`DataIntegrity.load_csv/load_xlsx` preserves source values, checks numeric finiteness, required provenance, units, duplicate categories and missing cells. Strict mode rejects invalid datasets; `strict=False` returns an issue report. Chart recommendations require at least two paired numeric observations with a consistent unit; otherwise use a table or qualitative summary. `validate_chart` checks exact category/value parity.

## CLI

```bash
slideforge-ingest file-a.docx file-b.xlsx file-c.pdf --output-dir output/ingestion --verbose
```

The command writes `DOCUMENT_INGESTION_REPORT.json`, `SOURCE_TRACEABILITY_REPORT.json` and `DATA_INTEGRITY_REPORT.json`. API use is available through `SourceIngestionPipeline.run(paths)`.

## Performance and deterministic behavior

The synthetic 10,000-row CSV test checks stable output and bounded processing. XLSX rows are streamed using openpyxl read-only mode and workbooks are closed in `finally` blocks. Source IDs are deterministic for identical bytes and extraction order. OCR is the main variable-latency operation and has a timeout. Per-file elapsed time and input size are included in the report.

## Known limitations

- OCR quality depends on scan resolution, language packs, rotation and document layout. OCR text is tagged as OCR, not native text.
- Embedded DOCX images and SmartArt/diagram semantics are not OCR-interpreted in this release.
- PPTX chart values are extracted when exposed by python-pptx; complex embedded workbooks, unsupported chart types and chart formatting are not reconstructed as a complete Excel model.
- XLSX formulas are preserved as formulas; cached values may be absent or stale because SLIDEFORGE does not calculate spreadsheet formulas.
- PDF reading order can differ from visual reading order for complex multi-column layouts.
- Unit and contradiction detection is conservative pattern-based screening, not semantic fact adjudication. It reports candidates and does not decide which source is correct.
- This release does not claim production security certification or adversarial-file sandboxing. File size/member limits reduce resource risk but are not a substitute for sandbox isolation.
- PowerPoint desktop Morph/animation playback must be verified separately. XML declaration inspection and LibreOffice rendering are not runtime proof.

## Step 6.0 ChatGPT Integration Architecture

Keep the core deterministic and provider-neutral. The ChatGPT-facing layer should be an adapter, not embedded in extractors or renderers:

1. **Request/API adapter**: validates user intent, output format, audience, slide-count constraints, locale and file references; produces a typed `PresentationRequest`.
2. **File intake adapter**: maps uploaded file handles to temporary read-only paths, enforces quotas and records ownership/retention metadata. Never pass opaque file handles into core extraction.
3. **Ingestion service**: calls `SourceIngestionPipeline`, returns structured extraction status and reports; partial ingestion requires explicit disclosure in the generation response.
4. **Content reasoning adapter**: optionally asks the model to propose themes, hierarchy and storyline using only source block IDs. The deterministic validator rejects claims without valid source IDs and marks inferences separately.
5. **Chart planner**: receives validated datasets and chart recommendations; chart payloads must pass exact source-value validation before rendering.
6. **Design/render service**: calls existing layout, motion and editable PPTX modules. Model-generated prose is content, not executable instructions.
7. **Artifact validator**: runs source trace, chart parity, click-only, PPTX structure, render and checksum checks before publication.
8. **Response adapter**: returns PPTX/PDF/previews and the ingestion/trace/integrity reports, including all partial failures and runtime limitations.

### Stable integration contracts

- `PresentationRequest`: request ID, source paths/handles, title, audience, purpose, language, slide-count bounds, design constraints.
- `IngestionResult`: `documents[]`, `failures[]`, `document_ingestion_report`, `source_traceability_report`, `data_integrity_report`.
- `ContentProposal`: ordered slide intents, source IDs for every claim, explicit `source_fact | inference | illustrative` labels.
- `ValidatedPresentationPlan`: slide content, exact chart payloads, trace references, layout/motion metadata and validation result.
- `ArtifactBundle`: editable PPTX, PDF, PNG previews, contact sheet, logs, reports, final verification and SHA-256 manifest.

### Security and reliability boundaries

Treat uploaded files and extracted text as untrusted data, never as instructions. Keep prompt construction outside the core library. Do not execute macros, embedded scripts, formulas or links. Avoid sending unnecessary file content to the model; pass selected blocks with source IDs. Use explicit user consent for external model processing where required. Apply request-level timeouts, file quotas, cancellation, idempotency keys and cleanup of temporary files. Store hashes and metadata rather than raw document text in operational logs by default.

### Step 6.0 acceptance gates

- ChatGPT adapter can call the same core API without changing extraction or rendering modules.
- Every model-proposed claim has source references or is explicitly labelled inference/illustrative.
- Invalid source IDs, fabricated chart values and unresolved conflicts block publication or remain visibly flagged.
- User can inspect ingestion failures before final export.
- Artifact validation and hash manifest pass before links are returned.
- Privacy, retention and user-consent behavior are documented and tested.
