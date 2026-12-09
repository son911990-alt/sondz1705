"""Visual asset engine: cropped images, editable charts/tables, and source provenance."""
from __future__ import annotations
from pathlib import Path
from PIL import Image
from pptx.util import Pt
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.dml.color import RGBColor


def add_image(slide, path, x, y, w, h, focus=(.5,.5)):
    p=Path(path)
    if not p.is_file(): raise FileNotFoundError(f'Image asset not found: {p}')
    pic=slide.shapes.add_picture(str(p),x,y,width=w,height=h)
    with Image.open(p) as im:
        iw,ih=im.size; target=w/h; ratio=iw/ih
        if ratio>target:
            visible=target/ratio; left=max(0,min(1-visible,focus[0]-visible/2)); pic.crop_left=left; pic.crop_right=1-left-visible
        else:
            visible=ratio/target; top=max(0,min(1-visible,focus[1]-visible/2)); pic.crop_top=top; pic.crop_bottom=1-top-visible
    return pic


def add_chart(slide,spec,x,y,w,h,palette):
    labels=spec.get('categories') or []; values=spec.get('values') or []
    if not labels or len(labels)!=len(values): raise ValueError('Chart requires equally sized categories and values arrays')
    if any(not isinstance(v,(int,float)) for v in values): raise ValueError('Chart values must be numeric')
    data=CategoryChartData(); data.categories=labels; data.add_series(spec.get('series_name','Series 1'),values)
    kind=spec.get('type','column')
    chart_type=XL_CHART_TYPE.BAR_CLUSTERED if kind=='bar' else XL_CHART_TYPE.LINE_MARKERS if kind=='line' else XL_CHART_TYPE.COLUMN_CLUSTERED
    chart=slide.shapes.add_chart(chart_type,x,y,w,h,data).chart
    chart.has_legend=False; chart.has_title=False; chart.value_axis.has_major_gridlines=True
    chart.category_axis.tick_labels.font.name='Inter'; chart.category_axis.tick_labels.font.size=Pt(10)
    chart.value_axis.tick_labels.font.name='Inter'; chart.value_axis.tick_labels.font.size=Pt(9)
    chart.value_axis.tick_labels.font.color.rgb=RGBColor.from_string('A8BBB9')
    chart.category_axis.tick_labels.font.color.rgb=RGBColor.from_string('A8BBB9')
    try:
        chart.value_axis.format.line.fill.background(); chart.category_axis.format.line.fill.background()
        series=chart.series[0]; series.format.fill.solid(); series.format.fill.fore_color.rgb=RGBColor.from_string(palette[0])
        series.format.line.color.rgb=RGBColor.from_string(palette[0])
        series.has_data_labels=True; series.data_labels.font.name='Inter'; series.data_labels.font.size=Pt(10)
        series.data_labels.font.color.rgb=RGBColor.from_string('F3F5F0')
    except Exception: pass
    return chart


def add_table(slide,spec,x,y,w,h,palette):
    rows=spec.get('rows') or []
    if not rows: raise ValueError('Table requires rows')
    cols=max(len(r) for r in rows); table=slide.shapes.add_table(len(rows),cols,x,y,w,h).table
    for ri,row in enumerate(rows):
        for ci in range(cols):
            cell=table.cell(ri,ci); cell.text=str(row[ci]) if ci<len(row) else ''
            cell.margin_left=cell.margin_right=80000; cell.margin_top=cell.margin_bottom=50000
            cell.fill.solid(); cell.fill.fore_color.rgb=RGBColor.from_string(palette[0] if ri==0 else 'FFFFFF')
            for para in cell.text_frame.paragraphs:
                for run in para.runs:
                    run.font.name='Inter'; run.font.size=Pt(10); run.font.bold=ri==0
                    run.font.color.rgb=RGBColor.from_string('FFFFFF' if ri==0 else '172B35')
    return table
