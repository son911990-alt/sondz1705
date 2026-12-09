from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

from slideforge.pptx_builder.visual_quality import inspect_visual_quality


def _visual_deck(path, *, panel=False, sparse=False):
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    if not sparse:
        image_path = path.with_name('background.png')
        Image.new('RGB', (1200, 700), (20, 40, 50)).save(image_path)
        slide.shapes.add_picture(str(image_path), 0, 0, width=Inches(13.333), height=Inches(7.5))
    if panel:
        backplate = slide.shapes.add_shape(1, Inches(.8), Inches(1), Inches(6), Inches(2))
        backplate.name = '!!title-backplate'
    title = slide.shapes.add_textbox(Inches(1), Inches(1.2), Inches(5.5), Inches(.8))
    title.name = '!!deck-title'
    title.text = 'A readable title'
    title.text_frame.paragraphs[0].font.size = Pt(32)
    if sparse:
        title.text_frame.paragraphs[0].font.color.rgb = RGBColor(255, 255, 255)
        for n in range(6):
            extra = slide.shapes.add_textbox(Inches(1), Inches(2.2+n*.32), Inches(3), Inches(.25))
            extra.text = f'Closing reflection line number {n+1}'
            extra.text_frame.paragraphs[0].font.size = Pt(12)
    else:
        for n in range(5):
            shape = slide.shapes.add_shape(1, Inches(1+n), Inches(3), Inches(.8), Inches(.8))
            shape.fill.solid()
            shape.fill.fore_color.rgb = RGBColor(50+n*10, 90, 100)
            label = slide.shapes.add_textbox(Inches(1+n), Inches(4), Inches(.9), Inches(.4))
            label.text = f'Programme {n+1}'
            label.text_frame.paragraphs[0].font.size = Pt(14)
    prs.save(path)


def test_title_over_image_requires_explicit_backplate(tmp_path):
    no_panel = tmp_path / 'without-panel.pptx'
    _visual_deck(no_panel)
    report = inspect_visual_quality(no_panel)
    assert any(w['code'] == 'TITLE_OVER_IMAGE_WITHOUT_BACKPLATE' for w in report['warnings'])

    panel = tmp_path / 'with-panel.pptx'
    _visual_deck(panel, panel=True)
    report = inspect_visual_quality(panel)
    assert not any(w['code'] == 'TITLE_OVER_IMAGE_WITHOUT_BACKPLATE' for w in report['warnings'])


def test_underfilled_text_only_slide_is_reported(tmp_path):
    path = tmp_path / 'sparse.pptx'
    _visual_deck(path, sparse=True)
    report = inspect_visual_quality(path)
    assert report['slides'][0]['density'] == 'sparse'
    assert report['slide_visual_reviews'][0]['components']['content_density'] < 100


def test_quality_report_states_human_review_limit(tmp_path):
    path = tmp_path / 'review-scope.pptx'
    _visual_deck(path, panel=True)
    report = inspect_visual_quality(path)
    assert report['visual_review_status'].startswith('AUTOMATED_STRUCTURAL_REVIEW_ONLY')


def test_source_trace_below_readability_target_is_flagged(tmp_path):
    path = tmp_path / 'small-source-trace.pptx'
    _visual_deck(path, panel=True)
    prs = Presentation(path)
    trace = prs.slides[0].shapes.add_textbox(Inches(1), Inches(6.8), Inches(10), Inches(.3))
    trace.name = 'SOURCE_TRACE_FOOTER'
    trace.text = 'SOURCE · programme.docx · paragraph 1'
    trace.text_frame.paragraphs[0].font.size = Pt(9.5)
    prs.save(path)
    report = inspect_visual_quality(path)
    assert any(w['code'] == 'SOURCE_TRACE_FONT_TOO_SMALL' for w in report['warnings'])
