"""End-to-end deterministic orchestration for SLIDEFORGE design planning.

The orchestrator coordinates existing planning modules. It does not build PPTX
files or claim that planned motion has been played in PowerPoint.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
from typing import Any

from slideforge.dde.engine import build_design_brief
from slideforge.layout_registry.registry import DEFAULT_REGISTRY
from slideforge.layout_registry.selection import LayoutSelectionEngine
from slideforge.layout_registry.variation import LayoutVariationEngine
from slideforge.motion_planner.planner import MotionPlanner

LOGGER = logging.getLogger("slideforge.pipeline")

class PipelineInputError(ValueError): pass
class PipelineStageError(RuntimeError):
    def __init__(self, stage: str, message: str, partial: dict[str, Any]):
        super().__init__(f"{stage}: {message}")
        self.stage, self.partial = stage, partial


def _require_object(value: Any, name: str) -> dict:
    if not isinstance(value, dict): raise PipelineInputError(f"'{name}' must be an object")
    return value


def normalize_input(raw: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize the pipeline envelope without mutating caller data."""
    if not isinstance(raw, dict): raise PipelineInputError("Input root must be a JSON object")
    project = _require_object(raw.get("project"), "project")
    dde = _require_object(raw.get("dde"), "dde")
    slides = raw.get("slides")
    if not isinstance(slides, list) or not slides: raise PipelineInputError("'slides' must be a non-empty array")
    title = str(project.get("title") or dde.get("project_title") or dde.get("topic") or "").strip()
    if not title: raise PipelineInputError("Missing project title: provide project.title or dde.topic")
    topic = str(dde.get("topic") or title).strip()
    normalized_slides = []
    missing = []
    for index, item in enumerate(slides, 1):
        if not isinstance(item, dict): raise PipelineInputError(f"slides[{index-1}] must be an object")
        slide = deepcopy(item)
        slide.setdefault("slide_number", index)
        slide.setdefault("slide_id", f"slide-{index:02d}")
        slide["title"] = str(slide.get("title") or "").strip()
        if not slide["title"]: missing.append(f"slides[{index-1}].title")
        slide.setdefault("intent", "explanation")
        slide.setdefault("content_type", "explanation")
        slide.setdefault("content_summary", "")
        slide.setdefault("text", slide["content_summary"])
        slide["text"] = str(slide.get("text") or "")
        slide["content_summary"] = str(slide.get("content_summary") or slide["text"])
        slide.setdefault("objects", [{
            "object_id": f"{slide['slide_id']}-title", "object_type": "text",
            "role": "title", "bounds": {"x": .08, "y": .08, "w": .84, "h": .14},
            "state": {"text": slide["title"]}
        }])
        normalized_slides.append(slide)
    if missing: raise PipelineInputError("Missing required slide data: " + ", ".join(missing))
    dde_data = deepcopy(dde)
    dde_data["project_title"] = title
    dde_data["topic"] = topic
    dde_data.setdefault("slide_plan", [{k: v for k, v in s.items() if k not in ("objects", "animations")} for s in normalized_slides])
    dde_data.setdefault("purpose", project.get("purpose"))
    dde_data.setdefault("audience", project.get("audience"))
    dde_data.setdefault("delivery_context", project.get("delivery_context", "16:9 presentation"))
    dde_data.setdefault("language", project.get("language", "vi-VN"))
    return {"project": {**deepcopy(project), "title": title, "topic": topic}, "dde": dde_data,
            "slides": normalized_slides, "pipeline": deepcopy(raw.get("pipeline") or {})}


class PipelineOrchestrator:
    def __init__(self, registry=DEFAULT_REGISTRY, *, logger=None):
        self.registry = registry
        self.selection = LayoutSelectionEngine(registry)
        self.variation = LayoutVariationEngine(registry)
        self.motion = MotionPlanner()
        self.logger = logger or LOGGER

    def run_smart_content(self, content: str | dict[str, Any], *, title: str | None = None,
                          audience: str | None = None, purpose: str | None = None,
                          slide_count: int | None = None) -> dict[str, Any]:
        """Analyze raw content and return a source-grounded story/layout plan.

        This additive entry point leaves the stable legacy pipeline unchanged.
        """
        from slideforge.design_intelligence import SmartPresentationEngine
        return SmartPresentationEngine().build_plan(content, title=title, audience=audience,
                                                     purpose=purpose, slide_count=slide_count)

    def generate_smart_pptx(self, content: str | dict[str, Any], output_path: str, *, title: str | None = None,
                           audience: str | None = None, purpose: str | None = None,
                           slide_count: int | None = None, asset_directory: str | None = None) -> dict[str, Any]:
        """Full-auto additive path: raw content -> story/layout plan -> editable PPTX."""
        from slideforge.design_intelligence import SmartPresentationEngine
        return SmartPresentationEngine().export_pptx(content,output_path,title=title,audience=audience,
            purpose=purpose,slide_count=slide_count,asset_directory=asset_directory)

    def run(self, raw: dict[str, Any]) -> dict[str, Any]:
        started = datetime.now(timezone.utc).isoformat()
        logs: list[dict[str, Any]] = []
        partial: dict[str, Any] = {"project": deepcopy(raw.get("project")) if isinstance(raw, dict) else None}
        def stage(name, fn):
            self.logger.info("pipeline.stage.start stage=%s", name)
            try:
                value = fn()
                logs.append({"stage": name, "status": "success", "timestamp": datetime.now(timezone.utc).isoformat()})
                partial["stage_log"] = deepcopy(logs)
                self.logger.info("pipeline.stage.success stage=%s", name)
                return value
            except Exception as exc:
                logs.append({"stage": name, "status": "failed", "error": str(exc), "timestamp": datetime.now(timezone.utc).isoformat()})
                partial["stage_log"] = deepcopy(logs)
                self.logger.exception("pipeline.stage.failed stage=%s", name)
                raise PipelineStageError(name, str(exc), deepcopy(partial)) from exc

        normalized = stage("input_manager", lambda: normalize_input(raw))
        partial["normalized_input"] = normalized
        brief = stage("dde_engine", lambda: build_design_brief(normalized["dde"]))
        partial["design_brief"] = brief
        slides_for_layout = [{**s, "text": s.get("text", s.get("content_summary", ""))} for s in normalized["slides"]]
        layout_map = stage("layout_selection", lambda: self.selection.select(brief, slides_for_layout))
        partial["layout_map"] = layout_map

        variations = []
        def build_variations():
            for slide, selected in zip(normalized["slides"], layout_map["slide_layout_map"]):
                variant = slide.get("layout_variant", "balanced")
                try:
                    result = self.variation.create(selected["layout_id"], variant=variant, text_words=len(slide.get("text", "").split()),
                        has_image=bool(slide.get("has_image", False)), has_chart=bool(slide.get("has_chart", False)),
                        aspect_ratio=brief["design_tokens"].get("canvas", "16:9"), style_tokens=brief["design_tokens"])
                    fallback_used = False
                except Exception:
                    if not normalized["pipeline"].get("enable_fallbacks", True): raise
                    self.logger.warning("pipeline.fallback stage=layout_variation slide=%s requested=%s fallback=balanced", slide["slide_id"], variant)
                    result = self.variation.create(selected["layout_id"], variant="balanced", text_words=len(slide.get("text", "").split()),
                        has_image=bool(slide.get("has_image", False)), has_chart=bool(slide.get("has_chart", False)),
                        aspect_ratio=brief["design_tokens"].get("canvas", "16:9"), style_tokens=brief["design_tokens"])
                    fallback_used = True
                variations.append({"slide_number": selected["slide_number"], "slide_id": slide["slide_id"],
                    "layout_id": selected["layout_id"], "requested_variant": variant, "fallback_used": fallback_used, "variation": result})
            return variations
        variations = stage("layout_variation", build_variations)
        partial["layout_variations"] = variations

        motion_sources = []
        for slide, selected in zip(normalized["slides"], layout_map["slide_layout_map"]):
            source = deepcopy(slide)
            source["layout_id"] = selected["layout_id"]
            motion_sources.append(source)
        motion_map = stage("motion_planner", lambda: self.motion.build(
            motion_sources, design_brief=brief, layout_registry=self.registry))
        partial["motion_map"] = motion_map

        validation = {
            "valid": bool(motion_map.get("validation", {}).get("valid")) and len(layout_map["slide_layout_map"]) == len(normalized["slides"]) and len(variations) == len(normalized["slides"]),
            "errors": [], "warnings": [],
            "checks": {"slide_count_matches": len(layout_map["slide_layout_map"]) == len(normalized["slides"]),
                       "variation_count_matches": len(variations) == len(normalized["slides"]),
                       "motion_map_valid": bool(motion_map.get("validation", {}).get("valid")),
                       "runtime_status_not_tested": motion_map.get("runtime_status") == "not_tested"}}
        if not validation["valid"]: validation["errors"].append("One or more cross-module consistency checks failed")
        plan = {
            "schema_version": "1.0", "plan_type": "SLIDEFORGE Unified Design Plan", "generated_at": datetime.now(timezone.utc).isoformat(),
            "project_metadata": {**normalized["project"], "created_at": normalized["project"].get("created_at"), "slide_count": len(normalized["slides"]), "aspect_ratio": brief["project"].get("aspect_ratio", "16:9")},
            "design_brief": brief, "selected_style": brief["design_decision"]["primary_style"],
            "asset_library": deepcopy(raw.get("asset_library") or {}), "asset_sources": deepcopy(raw.get("asset_sources") or {}), "visual_theme": raw.get("visual_theme"),
            "global_design_tokens": brief["design_tokens"],
            "slide_structure": [{k: v for k, v in s.items() if k not in ("objects", "animations")} for s in normalized["slides"]],
            "layout_map": layout_map, "layout_variations": variations, "motion_map": motion_map,
            "validation": validation,
            "execution": {"started_at": started, "completed_at": datetime.now(timezone.utc).isoformat(), "status": "success" if validation["valid"] else "failed", "stage_log": logs},
            "implementation_scope": {"pptx_builder": "not_implemented", "powerpoint_runtime_verification": "not_performed", "motion_verification_level": "V0"}
        }
        return plan


def run_pipeline_file(input_path: str | Path, output_path: str | Path, *, log_path: str | Path | None = None) -> dict:
    input_path, output_path = Path(input_path), Path(output_path)
    with input_path.open("r", encoding="utf-8") as handle: raw = json.load(handle)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        plan = PipelineOrchestrator().run(raw)
    except PipelineStageError as exc:
        partial_path = output_path.with_name(output_path.stem + ".partial" + output_path.suffix)
        partial_payload = {"pipeline_status": "failed", "failed_stage": exc.stage, "error": str(exc),
                           "partial_results": exc.partial, "pptx_builder": "not_implemented"}
        partial_path.write_text(json.dumps(partial_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if log_path:
            Path(log_path).parent.mkdir(parents=True, exist_ok=True)
            Path(log_path).write_text(json.dumps(exc.partial.get("stage_log", []), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        exc.partial_output_path = str(partial_path)
        raise
    output_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if log_path:
        Path(log_path).parent.mkdir(parents=True, exist_ok=True)
        Path(log_path).write_text(json.dumps(plan["execution"]["stage_log"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return plan
