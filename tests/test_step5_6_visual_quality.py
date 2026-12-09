import json
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from slideforge.pptx_builder.visual_quality import inspect_visual_quality


def _deck(path, font=18, width=8, height=1):
    prs=Presentation(); prs.slide_width=Inches(13.333); prs.slide_height=Inches(7.5)
    slide=prs.slides.add_slide(prs.slide_layouts[6])
    box=slide.shapes.add_textbox(Inches(1), Inches(1), Inches(width), Inches(height))
    box.name='body-copy'; box.text='Readable body copy for a visual quality test.'
    box.text_frame.paragraphs[0].font.size=Pt(font)
    prs.save(path)


def test_accepts_readable_editable_pptx(tmp_path):
    p=tmp_path/'ok.pptx'; _deck(p)
    result=inspect_visual_quality(p)
    assert result['valid'] and result['score']==100


def test_rejects_body_font_below_floor(tmp_path):
    p=tmp_path/'small.pptx'; _deck(p,font=7)
    result=inspect_visual_quality(p)
    assert not result['valid']
    assert any(x['code']=='BODY_FONT_TOO_SMALL' for x in result['errors'])


def test_rejects_text_overflow_risk(tmp_path):
    p=tmp_path/'overflow.pptx'; _deck(p,font=30,width=1,height=.2)
    result=inspect_visual_quality(p)
    assert any(x['code']=='TEXT_OVERFLOW_RISK' for x in result['errors'])


def test_provenance_footer_is_metadata_exception(tmp_path):
    p=tmp_path/'trace.pptx'; prs=Presentation(); prs.slide_width=Inches(13.333); s=prs.slides.add_slide(prs.slide_layouts[6])
    box=s.shapes.add_textbox(Inches(1),Inches(1),Inches(8),Inches(1)); box.text='Readable heading'; box.text_frame.paragraphs[0].font.size=Pt(24)
    trace=s.shapes.add_textbox(Inches(8), Inches(7.2), Inches(4), Inches(.15)); trace.name='SOURCE_TRACE_01'; trace.text='SOURCE TRACE: B001'; trace.text_frame.paragraphs[0].font.size=Pt(5.5)
    prs.save(p); result=inspect_visual_quality(p)
    assert result['valid']
    assert not any(x['code']=='BODY_FONT_TOO_SMALL' for x in result['errors'])


def test_layout_repetition_is_reported_without_mutating_source(tmp_path):
    p=tmp_path/'layout.pptx'; _deck(p)
    audit=tmp_path/'audit.json'; audit.write_text(json.dumps([{'layout_id':'L1'}]*4+[{'layout_id':'L2'}]),encoding='utf-8')
    result=inspect_visual_quality(p,audit)
    assert result['layout_analysis']['repeated_layouts']=={'L1':4}
    assert result['layout_analysis']['recommendations']


def test_detects_unintended_image_aspect_stretch(tmp_path):
    from PIL import Image
    p=tmp_path/'stretched.pptx'; image=tmp_path/'square.png'
    Image.new('RGB',(500,500),'red').save(image)
    prs=Presentation(); prs.slide_width=Inches(13.333); prs.slide_height=Inches(7.5)
    slide=prs.slides.add_slide(prs.slide_layouts[6]); slide.shapes.add_picture(str(image),Inches(1),Inches(1),width=Inches(2),height=Inches(1))
    prs.save(p); result=inspect_visual_quality(p)
    assert any(x['code']=='IMAGE_ASPECT_STRETCH_RISK' for x in result['errors'])


def test_flags_low_sharpness_image_for_review(tmp_path):
    from PIL import Image
    p=tmp_path/'soft.pptx'; image=tmp_path/'flat.png'
    Image.new('RGB',(800,800),(128,128,128)).save(image)
    prs=Presentation(); prs.slide_width=Inches(13.333); prs.slide_height=Inches(7.5)
    slide=prs.slides.add_slide(prs.slide_layouts[6]); slide.shapes.add_picture(str(image),Inches(1),Inches(1),width=Inches(2),height=Inches(2))
    prs.save(p); result=inspect_visual_quality(p)
    assert any(x['code']=='LOW_SHARPNESS_IMAGE_REVIEW' for x in result['warnings'])
