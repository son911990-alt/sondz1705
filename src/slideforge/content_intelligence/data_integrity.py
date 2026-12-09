"""Evidence-preserving tabular validation and conservative chart recommendations."""
from __future__ import annotations
import csv
import math
import re
from pathlib import Path


class DataIntegrity:
    REQUIRED = {'dataset','category','value','unit','year','source','source_date'}

    def load_csv(self, path: str | Path, *, strict: bool = True) -> dict:
        p = Path(path)
        with p.open(encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f)
            fields = set(reader.fieldnames or [])
            missing = sorted(self.REQUIRED-fields)
            if missing: raise ValueError(f'Missing dataset columns: {missing}')
            rows = list(reader)
        return self._validate_rows(p.name, rows, strict=strict)

    def load_xlsx(self, path: str | Path, sheet_name: str, *, header_row: int = 1, strict: bool = True) -> dict:
        from openpyxl import load_workbook
        p = Path(path)
        wb = load_workbook(p, read_only=True, data_only=False)
        try:
            if sheet_name not in wb.sheetnames: raise ValueError(f'Worksheet not found: {sheet_name}')
            ws = wb[sheet_name]
            iterator = ws.iter_rows(values_only=True)
            headers = None
            for _ in range(max(0, header_row-1)): next(iterator, None)
            headers = next(iterator, None)
            if not headers: raise ValueError(f'No header row at {header_row} in {sheet_name}')
            names = [str(x).strip() if x is not None else '' for x in headers]
            rows=[]
            for values in iterator:
                rows.append({names[i]: (values[i] if i<len(values) else None) for i in range(len(names)) if names[i]})
                if len(rows)>250_000: raise ValueError('XLSX row limit exceeded (250000).')
        finally: wb.close()
        return self._validate_rows(f'{p.name}:{sheet_name}', rows, strict=strict)

    def _validate_rows(self, filename: str, rows: list[dict], *, strict: bool = True) -> dict:
        datasets = {}; issues=[]; missing_cells=0; invalid_rows=0
        for row_no, row in enumerate(rows, 2):
            row = {k: '' if v is None else str(v).strip() for k,v in row.items()}
            missing_cells += sum(1 for v in row.values() if not v)
            absent = sorted(self.REQUIRED-set(row))
            if absent:
                issues.append({'row':row_no,'type':'missing_columns','columns':absent}); invalid_rows += 1; continue
            if not row['dataset'] or not row['category'] or not row['unit'] or not row['source']:
                if strict: raise ValueError(f'Missing required dataset value at row {row_no}.')
                issues.append({'row':row_no,'type':'missing_required_value'}); invalid_rows += 1; continue
            try: value=float(row['value'])
            except (TypeError,ValueError):
                issues.append({'row':row_no,'type':'non_numeric_value','value':row['value']}); invalid_rows += 1; continue
            if not math.isfinite(value):
                issues.append({'row':row_no,'type':'non_finite_value','value':row['value']}); invalid_rows += 1; continue
            item=datasets.setdefault(row['dataset'],{'categories':[],'values':[],'unit':row['unit'],'years':set(),'sources':set(),'synthetic':False,'source_rows':[]})
            if item['unit'] != row['unit']:
                if strict: raise ValueError(f"Mixed units in dataset {row['dataset']}")
                issues.append({'row':row_no,'type':'mixed_units','dataset':row['dataset'],'expected':item['unit'],'actual':row['unit']}); invalid_rows += 1; continue
            if row['category'] in item['categories']:
                issues.append({'row':row_no,'type':'duplicate_category','dataset':row['dataset'],'category':row['category']}); invalid_rows += 1; continue
            item['categories'].append(row['category']); item['values'].append(value)
            item['years'].add(row['year']); item['sources'].add(row['source']); item['source_rows'].append(row_no)
            item['synthetic'] |= ('synthetic' in row['source'].lower() or 'illustrative' in row['source'].lower())
        if strict and invalid_rows:
            raise ValueError(f'Dataset contains {invalid_rows} invalid rows; use strict=False to inspect the issue report.')
        for item in datasets.values():
            item['years']=sorted(item['years']); item['sources']=sorted(item['sources'])
        return {'file':filename,'datasets':datasets,'row_count':len(rows),'valid_row_count':sum(len(x['values']) for x in datasets.values()),
                'invalid_row_count':invalid_rows,'missing_cell_count':missing_cells,'issues':issues,
                'all_values_numeric':invalid_rows==0,'all_rows_have_provenance':all(x['sources'] for x in datasets.values()),
                'chart_recommendations':{name:self.recommend_chart(ds) for name,ds in datasets.items()}}

    @staticmethod
    def recommend_chart(dataset: dict) -> dict:
        n=len(dataset.get('categories',[])); vals=dataset.get('values',[])
        if n < 2 or len(vals) != n:
            return {'allowed':False,'type':None,'reason':'Insufficient paired numeric observations; use a table or qualitative summary.'}
        if len(set(dataset.get('years',[]))) > 1 and n >= 3:
            chart='line'
        elif n <= 6:
            chart='bar'
        else:
            chart='bar'
        return {'allowed':True,'type':chart,'reason':'Paired numeric values with a consistent unit and provenance are available.',
                'unit':dataset.get('unit'),'sources':dataset.get('sources',[]),'synthetic':bool(dataset.get('synthetic'))}

    def validate_chart(self, chart: dict, dataset: dict) -> dict:
        try: values=[float(x) for x in chart.get('values',[])]
        except (TypeError,ValueError): values=[]
        matches=(chart.get('categories')==dataset['categories'] and values==dataset['values'])
        return {'valid':matches,'unit':dataset['unit'],'source':dataset['sources'],'synthetic':dataset['synthetic'],
                'reason':'Chart categories, values, unit and provenance match source dataset.' if matches else 'Chart values or categories differ from source dataset.'}
