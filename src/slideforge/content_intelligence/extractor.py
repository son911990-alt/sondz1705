"""Bounded, structure-preserving multi-format ingestion with explicit provenance and recovery.

The extractor never silently discards an unreadable region: every document carries a
status, warnings, errors and per-block source locator. Optional OCR is attempted only
when the required runtime is present and is reported as such.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
import time
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET


class SourceExtractor:
    SUPPORTED = {'.txt', '.md', '.csv', '.json', '.docx', '.pptx', '.xlsx', '.pdf',
                 '.png', '.jpg', '.jpeg', '.tif', '.tiff', '.bmp', '.webp'}
    MAX_FILE_BYTES = 100 * 1024 * 1024
    MAX_ZIP_EXPANDED_BYTES = 500 * 1024 * 1024
    MAX_ZIP_MEMBERS = 20_000
    MAX_BLOCKS = 250_000
    MAX_PDF_PAGES = 2_000

    def __init__(self, *, enable_ocr: bool = True, timeout_seconds: int = 120):
        self.enable_ocr = enable_ocr
        self.timeout_seconds = timeout_seconds

    def extract(self, path: str | Path) -> dict:
        started = time.perf_counter()
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(p)
        if not p.is_file():
            raise ValueError(f'Input is not a regular file: {p}')
        size = p.stat().st_size
        if size > self.MAX_FILE_BYTES:
            raise ValueError(f'File exceeds {self.MAX_FILE_BYTES} byte limit: {size}')
        ext = p.suffix.lower()
        if ext not in self.SUPPORTED:
            raise ValueError(f'Unsupported source format: {ext or "<no extension>"}')

        digest = self._sha256(p)
        source_key = digest[:16]
        blocks: list[dict] = []
        warnings: list[str] = []
        errors: list[dict] = []
        stats: dict[str, Any] = {'bytes': size}
        method = 'unknown'
        try:
            if ext in {'.txt', '.md'}:
                raw = p.read_text(encoding='utf-8-sig')
                self._append_text(blocks, raw, p, source_key, 'text', 'file', warnings)
                method = 'plain_text'
            elif ext == '.csv':
                self._extract_csv(p, blocks, source_key, warnings, stats)
                method = 'csv_reader'
            elif ext == '.json':
                obj = json.loads(p.read_text(encoding='utf-8-sig'))
                raw = json.dumps(obj, ensure_ascii=False, indent=2)
                self._append_text(blocks, raw, p, source_key, 'json', 'file', warnings)
                method = 'json_parser'
            elif ext == '.pdf':
                method = self._extract_pdf(p, blocks, source_key, warnings, errors, stats)
            elif ext == '.docx':
                method = self._extract_docx(p, blocks, source_key, warnings, stats)
            elif ext == '.pptx':
                method = self._extract_pptx(p, blocks, source_key, warnings, stats)
            elif ext == '.xlsx':
                method = self._extract_xlsx(p, blocks, source_key, warnings, stats)
            else:
                method = self._extract_image(p, blocks, source_key, warnings, errors, stats)
        except Exception as exc:
            # Keep the strict single-file API fail-closed, while extract_many isolates it.
            raise ValueError(f'Extraction failed for {p.name} ({ext}): {type(exc).__name__}: {exc}') from exc

        if len(blocks) > self.MAX_BLOCKS:
            warnings.append(f'Block limit reached ({self.MAX_BLOCKS}); remaining content not extracted.')
            blocks = blocks[:self.MAX_BLOCKS]
        for i, block in enumerate(blocks, 1):
            block['block_index'] = i
            block.setdefault('id', f'{p.stem}:B{i:03d}')
            block.setdefault('source_id', f'SRC-{source_key}:{block["locator"]}:B{i:06d}')
            block.setdefault('source_file', p.name)
        text = '\n\n'.join(b['text'] for b in blocks)
        status = 'partial' if warnings or errors else ('empty' if not blocks else 'success')
        return {
            'source_file': p.name, 'source_path': str(p), 'format': ext[1:],
            'source_sha256': digest, 'source_key': source_key, 'text': text,
            'blocks': blocks, 'block_count': len(blocks), 'extraction_method': method,
            'status': status, 'warnings': warnings, 'errors': errors,
            'stats': {**stats, 'elapsed_seconds': round(time.perf_counter()-started, 4),
                      'extracted_blocks': len(blocks)},
        }

    def extract_many(self, paths) -> dict:
        docs, failures = [], []
        for path in paths:
            try:
                docs.append(self.extract(path))
            except Exception as exc:
                p = Path(path)
                failures.append({'source_file': p.name, 'source_path': str(p),
                                 'stage': 'extraction', 'error_type': type(exc).__name__,
                                 'message': str(exc), 'status': 'failed'})
        return {
            'documents': docs, 'failures': failures,
            'block_count': sum(d['block_count'] for d in docs),
            'source_files': [d['source_file'] for d in docs],
            'status': 'failed' if not docs else ('partial' if failures or any(d['status'] != 'success' for d in docs) else 'success'),
            'report': {'requested_files': len(docs)+len(failures), 'succeeded_files': len(docs),
                       'failed_files': len(failures), 'partial_files': sum(d['status']=='partial' for d in docs),
                       'empty_files': sum(d['status']=='empty' for d in docs)},
        }

    @staticmethod
    def _sha256(path: Path) -> str:
        h = hashlib.sha256()
        with path.open('rb') as f:
            for chunk in iter(lambda: f.read(1024*1024), b''):
                h.update(chunk)
        return h.hexdigest()

    @staticmethod
    def _add(blocks, text, kind, locator, **meta):
        value = str(text).strip() if text is not None else ''
        if value:
            blocks.append({'text': value, 'kind': kind, 'locator': locator, **meta})

    def _append_text(self, blocks, raw, p, source_key, kind, locator, warnings):
        # Preserve paragraph boundaries; do not split every line into unrelated fragments.
        chunks = [x.strip() for x in re.split(r'\n\s*\n', raw) if x.strip()]
        if not chunks and raw.strip(): chunks = [raw.strip()]
        for i, chunk in enumerate(chunks, 1):
            self._add(blocks, chunk, kind, f'{locator}:{i}')

    def _extract_csv(self, p, blocks, key, warnings, stats):
        with p.open(encoding='utf-8-sig', newline='') as f:
            sample = f.read(8192); f.seek(0)
            try: dialect = csv.Sniffer().sniff(sample, delimiters=',;\t|')
            except csv.Error: dialect = csv.excel
            reader = csv.reader(f, dialect)
            headers = next(reader, None)
            if not headers:
                warnings.append('CSV contains no rows.'); stats.update({'rows':0,'columns':0}); return
            self._add(blocks, ' | '.join(headers), 'table_header', 'row:1', row=1)
            missing = 0; row_count = 0; inconsistent = 0
            for n, row in enumerate(reader, 2):
                row_count += 1
                if row_count > 250_000: raise ValueError('CSV row limit exceeded (250000).')
                if len(row) != len(headers): inconsistent += 1
                padded = row + [''] * max(0, len(headers)-len(row))
                padded = padded[:len(headers)]
                missing += sum(1 for v in padded if not str(v).strip())
                self._add(blocks, ' | '.join(f'{headers[i] if i<len(headers) else "column"}: {v}' for i,v in enumerate(padded)),
                          'table_row', f'row:{n}', row=n, values=padded)
        stats.update({'rows': row_count, 'columns': len(headers), 'missing_cells': missing})
        if missing: warnings.append(f'CSV has {missing} missing/blank cells; values preserved as empty.')
        if inconsistent: warnings.append(f'CSV has {inconsistent} rows with inconsistent column counts; padded/truncated to header width and recorded.')

    def _check_zip(self, p):
        with zipfile.ZipFile(p) as z:
            infos = z.infolist()
            if len(infos) > self.MAX_ZIP_MEMBERS: raise ValueError('OOXML member-count limit exceeded.')
            total = sum(i.file_size for i in infos)
            if total > self.MAX_ZIP_EXPANDED_BYTES: raise ValueError('OOXML expanded-size limit exceeded.')
            bad = z.testzip()
            if bad: raise ValueError(f'Corrupt OOXML member: {bad}')

    def _extract_docx(self, p, blocks, key, warnings, stats):
        self._check_zip(p)
        from docx import Document
        doc = Document(p); para_no = table_no = 0
        body = doc.element.body
        from docx.oxml.table import CT_Tbl
        from docx.oxml.text.paragraph import CT_P
        from docx.table import Table
        from docx.text.paragraph import Paragraph
        for child in body.iterchildren():
            if isinstance(child, CT_P):
                para_no += 1; para = Paragraph(child, doc)
                style = para.style.name if para.style else 'Normal'
                kind = 'heading' if style.lower().startswith('heading') or style.lower() == 'title' else ('list_item' if 'list' in style.lower() else 'paragraph')
                self._add(blocks, para.text, kind, f'paragraph:{para_no}', style=style, level=self._heading_level(style))
            elif isinstance(child, CT_Tbl):
                table_no += 1; table = Table(child, doc)
                for ri, row in enumerate(table.rows, 1):
                    self._add(blocks, ' | '.join(c.text for c in row.cells), 'table_header' if ri==1 else 'table_row',
                              f'table:{table_no}:row:{ri}', table=table_no, row=ri)
        stats.update({'paragraphs': para_no, 'tables': table_no})
        if not blocks: warnings.append('DOCX body contained no extractable paragraphs or tables.')
        return 'python_docx'

    @staticmethod
    def _heading_level(style):
        m = re.search(r'(\d+)', style)
        return int(m.group(1)) if m else (0 if style.lower() == 'title' else None)

    def _extract_pptx(self, p, blocks, key, warnings, stats):
        self._check_zip(p)
        from pptx import Presentation
        from pptx.enum.shapes import MSO_SHAPE_TYPE
        prs = Presentation(p); image_count = table_count = chart_count = 0
        for si, slide in enumerate(prs.slides, 1):
            for sh_i, shape in enumerate(slide.shapes, 1):
                loc = f'slide:{si}:shape:{sh_i}'
                if shape.has_text_frame:
                    for pi, para in enumerate(shape.text_frame.paragraphs, 1):
                        txt = ''.join(r.text for r in para.runs) or para.text
                        self._add(blocks, txt, 'heading' if getattr(shape, 'is_placeholder', False) and getattr(shape.placeholder_format, 'type', None) == 1 else 'paragraph',
                                  f'{loc}:paragraph:{pi}', shape_name=shape.name)
                if shape.has_table:
                    table_count += 1
                    for ri, row in enumerate(shape.table.rows, 1):
                        self._add(blocks, ' | '.join(c.text for c in row.cells), 'table_header' if ri==1 else 'table_row',
                                  f'{loc}:table:{table_count}:row:{ri}', table=table_count, row=ri)
                if shape.has_chart:
                    chart_count += 1
                    ch = shape.chart
                    self._add(blocks, f'Chart {chart_count}: {ch.chart_type}', 'chart_metadata', f'{loc}:chart:{chart_count}')
                    for sidx, series in enumerate(ch.series, 1):
                        vals = list(series.values) if series.values is not None else []
                        cats = [str(c.label) for c in ch.plots[0].categories] if ch.plots and ch.plots[0].categories else []
                        self._add(blocks, f'{series.name}: ' + ' | '.join(f'{cats[i] if i<len(cats) else i+1}: {v}' for i,v in enumerate(vals)),
                                  'chart_series', f'{loc}:chart:{chart_count}:series:{sidx}', values=vals, categories=cats)
                if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                    image_count += 1
                    self._add(blocks, f'Embedded image {image_count}: {shape.image.ext}, {shape.image.size[0]}x{shape.image.size[1]} bytes={len(shape.image.blob)}',
                              'image_metadata', f'{loc}:image:{image_count}')
        stats.update({'slides': len(prs.slides), 'images': image_count, 'tables': table_count, 'charts': chart_count})
        return 'python_pptx'

    def _extract_xlsx(self, p, blocks, key, warnings, stats):
        self._check_zip(p)
        from openpyxl import load_workbook
        values_wb = load_workbook(p, read_only=True, data_only=True)
        formulas_wb = load_workbook(p, read_only=True, data_only=False)
        try:
            sheet_count = 0; row_count = 0; formula_count = 0; uncached_formula_count = 0
            for values_ws, formulas_ws in zip(values_wb.worksheets, formulas_wb.worksheets):
                sheet_count += 1; name = values_ws.title
                self._add(blocks, f'Sheet: {name}', 'sheet_heading', f'sheet:{name}')
                max_cols = max(values_ws.max_column or 0, formulas_ws.max_column or 0)
                for ri, (vr, fr) in enumerate(zip(values_ws.iter_rows(values_only=True), formulas_ws.iter_rows(values_only=True)), 1):
                    if ri > 250_000: raise ValueError(f'XLSX row limit exceeded in sheet {name}.')
                    row_count += 1; cells=[]; has_content=False
                    for ci in range(max_cols):
                        v = vr[ci] if ci < len(vr) else None
                        f = fr[ci] if ci < len(fr) else None
                        if v is not None or f is not None: has_content=True
                        if isinstance(f, str) and f.startswith('='):
                            formula_count += 1
                            if v is None: uncached_formula_count += 1
                            cells.append(f'{f} [cached={v!r}]')
                        else: cells.append('' if v is None else str(v))
                    if has_content:
                        self._add(blocks, ' | '.join(cells), 'table_header' if ri==1 else 'table_row',
                                  f'sheet:{name}:row:{ri}', sheet=name, row=ri)
            # Read Excel table definitions from OOXML relationships without loading the
            # full workbook into memory (read_only worksheets do not expose .tables).
            with zipfile.ZipFile(p) as archive:
                ns = {'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
                      'r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
                wbroot = ET.fromstring(archive.read('xl/workbook.xml'))
                relroot = ET.fromstring(archive.read('xl/_rels/workbook.xml.rels'))
                relmap = {x.attrib['Id']: x.attrib['Target'] for x in relroot}
                import posixpath
                for sheet in wbroot.findall('.//m:sheets/m:sheet', ns):
                    sheet_name = sheet.attrib.get('name','')
                    rel_id = sheet.attrib.get('{%s}id' % ns['r'])
                    target = relmap.get(rel_id, '')
                    sheet_path = posixpath.normpath(target.lstrip('/') if target.startswith('/') else posixpath.join('xl', target))
                    rel_path = posixpath.join(posixpath.dirname(sheet_path), '_rels', posixpath.basename(sheet_path) + '.rels')
                    if rel_path not in archive.namelist(): continue
                    sheet_rels = ET.fromstring(archive.read(rel_path))
                    for rel in sheet_rels:
                        if not rel.attrib.get('Type','').endswith('/table'): continue
                        table_target = rel.attrib.get('Target','')
                        table_path = posixpath.normpath(table_target.lstrip('/') if table_target.startswith('/') else posixpath.join(posixpath.dirname(sheet_path), table_target))
                        if table_path in archive.namelist():
                            table_root = ET.fromstring(archive.read(table_path))
                            table_name = table_root.attrib.get('displayName', table_root.attrib.get('name','Table'))
                            self._add(blocks, f"Excel table: {table_name} ref={table_root.attrib.get('ref','')}",
                                      'table_metadata', f'sheet:{sheet_name}:table:{table_name}')
            stats.update({'sheets': sheet_count, 'rows': row_count, 'formula_count': formula_count, 'uncached_formula_count': uncached_formula_count, 'formula_mode': 'formula_and_cached_value'})
            if uncached_formula_count: warnings.append(f'{uncached_formula_count} formulas have no cached result; formulas were preserved and not recalculated.')
        finally:
            values_wb.close(); formulas_wb.close()
        return 'openpyxl_streaming'

    def _extract_pdf(self, p, blocks, key, warnings, errors, stats):
        from pypdf import PdfReader
        reader = PdfReader(str(p), strict=False)
        if len(reader.pages) > self.MAX_PDF_PAGES: raise ValueError(f'PDF page limit exceeded ({self.MAX_PDF_PAGES}).')
        pages_without_text = []; total_chars = 0
        for i, page in enumerate(reader.pages, 1):
            try: text = page.extract_text() or ''
            except Exception as exc:
                text = ''; errors.append({'locator': f'page:{i}', 'error_type': type(exc).__name__, 'message': str(exc)})
            if text.strip():
                total_chars += len(text)
                self._append_text(blocks, text, p, key, 'paragraph', f'page:{i}', warnings)
            else: pages_without_text.append(i)
        stats.update({'pages': len(reader.pages), 'text_characters': total_chars, 'pages_without_text': pages_without_text})
        if pages_without_text:
            ocr_done = self._ocr_pdf_pages(p, pages_without_text, blocks, warnings, errors)
            if not ocr_done: warnings.append(f'No text layer on PDF pages {pages_without_text}; OCR unavailable or failed, pages remain unread.')
        return 'pypdf_text+ocr' if any(b.get('kind')=='ocr_text' for b in blocks) else 'pdf_text'

    def _ocr_pdf_pages(self, p, pages, blocks, warnings, errors):
        if not self.enable_ocr or not shutil.which('tesseract'):
            return False
        try:
            import fitz
            from PIL import Image
            import pytesseract
            with fitz.open(p) as pdf:
                for page_no in pages:
                    page = pdf.load_page(page_no-1)
                    pix = page.get_pixmap(matrix=fitz.Matrix(2,2), alpha=False)
                    img = Image.frombytes('RGB', [pix.width,pix.height], pix.samples)
                    try: text = pytesseract.image_to_string(img, timeout=min(self.timeout_seconds,60))
                    except Exception as exc:
                        errors.append({'locator':f'page:{page_no}:ocr','error_type':type(exc).__name__,'message':str(exc)}); continue
                    if text.strip(): self._add(blocks, text, 'ocr_text', f'page:{page_no}:ocr', extraction='tesseract')
                    else: warnings.append(f'OCR returned no text for PDF page {page_no}.')
            return True
        except Exception as exc:
            errors.append({'locator':'pdf:ocr','error_type':type(exc).__name__,'message':str(exc)})
            return False

    def _extract_image(self, p, blocks, key, warnings, errors, stats):
        from PIL import Image
        with Image.open(p) as im:
            stats.update({'image_width': im.width, 'image_height': im.height, 'image_mode': im.mode})
            im.load()
            if not self.enable_ocr or not shutil.which('tesseract'):
                warnings.append('Image loaded, but OCR unavailable or disabled; visible text was not extracted.')
                return 'image_metadata_only'
            import pytesseract
            try: text = pytesseract.image_to_string(im, timeout=min(self.timeout_seconds,60))
            except Exception as exc:
                errors.append({'locator':'image:ocr','error_type':type(exc).__name__,'message':str(exc)})
                warnings.append('Image decoded successfully, OCR failed; visible text may be missing.')
                return 'image_metadata_only'
            if text.strip(): self._add(blocks, text, 'ocr_text', 'image:ocr', extraction='tesseract')
            else: warnings.append('Image decoded successfully; OCR found no text.')
        return 'tesseract_ocr'
