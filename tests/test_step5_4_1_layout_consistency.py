"""Step 5.4.1 integration checks: metadata must agree with registry and rendered PPTX."""
import json
from pathlib import Path

from pptx import Presentation

from slideforge.design_intelligence.layout_engine import IntelligentLayoutEngine
from slideforge.layout_registry import DEFAULT_REGISTRY

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "output" / "STEP5_4_DEMO_REPORT.json"
PPTX = ROOT / "output" / "SLIDEFORGE_STEP5_4_SMART_DESIGN_DEMO.pptx"


def _report():
    return json.loads(REPORT.read_text(encoding="utf-8"))


def test_all_fifteen_slides_have_complete_registry_backed_layout_metadata():
    slides = _report()["layout_decisions"]["slides"]
    assert len(slides) == 15
    required = {"visual_family", "layout_id", "layout_name", "content_type", "selection_reason"}
    for slide in slides:
        assert required <= slide.keys()
        registered = IntelligentLayoutEngine().selector.registry.get(slide["layout_id"])
        assert slide["layout_name"] == registered["name"]
        assert slide["layout_id"] in slide["selection_reason"]
        assert slide["visual_family"] in slide["selection_reason"]


def test_timeline_uses_timeline_layout_and_rendered_timeline_objects():
    slide = _report()["layout_decisions"]["slides"][5]
    assert (slide["visual_family"], slide["layout_id"], slide["layout_name"]) == ("timeline", "L-04", "Timeline")
    prs = Presentation(str(PPTX))
    names = {shape.name for shape in prs.slides[5].shapes}
    assert "!!timeline-line" in names
    assert any(name.startswith("!!timeline-year-") for name in names)


def test_infographic_family_uses_card_or_diagram_layout_appropriate_to_content():
    slides = _report()["layout_decisions"]["slides"]
    card_grid, hub_diagram = slides[4], slides[13]
    assert (card_grid["visual_family"], card_grid["layout_id"]) == ("infographic", "L-03")
    assert (hub_diagram["visual_family"], hub_diagram["layout_id"], hub_diagram["layout_name"]) == ("infographic", "L-05", "Infographic")
    prs = Presentation(str(PPTX))
    assert sum(shape.name.startswith("!!mosaic-") for shape in prs.slides[4].shapes) >= 3
    assert "!!principle-center" in {shape.name for shape in prs.slides[13].shapes}


def test_data_visualization_decisions_match_three_native_powerpoint_charts():
    slides = _report()["layout_decisions"]["slides"]
    assert all((slides[i]["visual_family"], slides[i]["layout_id"]) == ("data_visualization", "L-06") for i in (6, 7, 8))
    prs = Presentation(str(PPTX))
    chart_slides = [i for i, slide in enumerate(prs.slides) if any(shape.has_chart for shape in slide.shapes)]
    assert chart_slides == [6, 7, 8]
    assert sum(1 for slide in prs.slides for shape in slide.shapes if shape.has_chart) == 3


def test_full_bleed_family_matches_actual_edge_to_edge_photo_geometry():
    slides = _report()["layout_decisions"]["slides"]
    assert (slides[0]["visual_family"], slides[0]["layout_id"]) == ("full_bleed_photography", "L-13")
    assert (slides[14]["visual_family"], slides[14]["layout_id"]) == ("closing_statement", "L-14")
    prs = Presentation(str(PPTX))
    for index in (0, 14):
        images = [shape for shape in prs.slides[index].shapes if shape.shape_type == 13]
        assert images
        assert any(shape.left <= 0 and shape.top <= 0 and shape.width >= prs.slide_width * .99 and shape.height >= prs.slide_height * .99 for shape in images)


def test_comparison_and_process_families_match_rendered_composition():
    slides = _report()["layout_decisions"]["slides"]
    assert (slides[9]["visual_family"], slides[9]["layout_id"], slides[9]["layout_name"]) == ("comparison", "L-08", "Comparison")
    assert (slides[10]["visual_family"], slides[10]["layout_id"], slides[10]["layout_name"]) == ("process_diagram", "L-11", "Process diagram")
    prs = Presentation(str(PPTX))
    assert any(shape.name.startswith("!!compare-panel-") for shape in prs.slides[9].shapes)
    assert sum(shape.name.startswith("!!process-card-") for shape in prs.slides[10].shapes) == 4


def test_clean_source_archive_fixture_contract_is_complete():
    required = [
        ROOT / "output" / "sample_design_brief.json",
        ROOT / "output" / "unified_design_plan_8_slides.json",
        ROOT / "output" / "visual_quality_12_slides_plan.json",
    ]
    assert all(path.is_file() for path in required)
    for path in required:
        json.loads(path.read_text(encoding="utf-8"))
