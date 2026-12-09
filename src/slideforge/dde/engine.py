"""Deterministic DDE scoring and Design Brief construction."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .catalog import CRITERIA_LABELS, STYLES, WEIGHTS

STYLE_IDS = tuple(STYLES.keys())
REQUIRED_CRITERIA = tuple(WEIGHTS.keys())

class DDEValidationError(ValueError):
    """Raised when the DDE input does not satisfy the contract."""


def _nonempty_string(value: Any, field: str, required: bool = False) -> str | None:
    if value is None or value == "":
        if required:
            raise DDEValidationError(f"'{field}' is required and must be a non-empty string.")
        return None
    if not isinstance(value, str):
        raise DDEValidationError(f"'{field}' must be a string.")
    value = value.strip()
    if not value and required:
        raise DDEValidationError(f"'{field}' is required and must be a non-empty string.")
    return value or None


def validate_input(data: dict[str, Any]) -> None:
    if not isinstance(data, dict):
        raise DDEValidationError("Input root must be a JSON object.")
    _nonempty_string(data.get("project_title"), "project_title")
    _nonempty_string(data.get("topic"), "topic", required=True)
    for field in ("purpose", "audience", "delivery_context", "language"):
        _nonempty_string(data.get(field), field)
    constraints = data.get("brand_constraints", {})
    if constraints is not None and not isinstance(constraints, dict):
        raise DDEValidationError("'brand_constraints' must be an object.")
    scores = data.get("style_scores")
    if not isinstance(scores, dict):
        raise DDEValidationError("'style_scores' must be an object containing all SF-01..SF-10.")
    missing_styles = sorted(set(STYLE_IDS) - set(scores))
    extra_styles = sorted(set(scores) - set(STYLE_IDS))
    if missing_styles or extra_styles:
        raise DDEValidationError(f"style_scores must contain exactly SF-01..SF-10; missing={missing_styles}, extra={extra_styles}.")
    for style_id in STYLE_IDS:
        row = scores[style_id]
        if not isinstance(row, dict):
            raise DDEValidationError(f"style_scores.{style_id} must be an object.")
        missing_criteria = sorted(set(REQUIRED_CRITERIA) - set(row))
        extra_criteria = sorted(set(row) - set(REQUIRED_CRITERIA) - {"notes"})
        if missing_criteria or extra_criteria:
            raise DDEValidationError(f"{style_id}: criteria mismatch; missing={missing_criteria}, extra={extra_criteria}.")
        for criterion in REQUIRED_CRITERIA:
            value = row[criterion]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 5:
                raise DDEValidationError(f"{style_id}.{criterion} must be a number from 0 to 5.")
        if "notes" in row and not isinstance(row["notes"], dict):
            raise DDEValidationError(f"{style_id}.notes must be an object of criterion rationale strings.")
    requested = data.get("requested_style")
    if requested is not None and requested not in STYLE_IDS:
        raise DDEValidationError(f"requested_style must be one of {', '.join(STYLE_IDS)}.")
    if "allow_secondary" in data and not isinstance(data["allow_secondary"], bool):
        raise DDEValidationError("allow_secondary must be a boolean.")


def _weighted_score(row: dict[str, Any]) -> float:
    return round(sum((float(row[k]) / 5.0) * weight * 5.0 for k, weight in WEIGHTS.items()), 4)


def _confidence(data: dict[str, Any]) -> tuple[str, list[str]]:
    missing = []
    for field in ("purpose", "audience", "delivery_context"):
        if not data.get(field):
            missing.append(field)
    if len(missing) == 0:
        return "high", missing
    if len(missing) == 1:
        return "medium", missing
    return "low", missing


def build_design_brief(data: dict[str, Any]) -> dict[str, Any]:
    """Score all ten styles and return a structured Design Brief.

    Style criterion ratings are supplied by the upstream assessment step (AI or
    human). This module validates and computes the weighted result; it does not
    pretend to infer nuanced semantic fit from keyword matching.
    """
    validate_input(data)
    rows = data["style_scores"]
    ranked = []
    for style_id, style in STYLES.items():
        raw = rows[style_id]
        score = _weighted_score(raw)
        criterion_results = {}
        for key in REQUIRED_CRITERIA:
            note = (raw.get("notes") or {}).get(key)
            criterion_results[key] = {
                "label": CRITERIA_LABELS[key],
                "score_0_to_5": float(raw[key]),
                "weight": WEIGHTS[key],
                "weighted_contribution": round((float(raw[key]) / 5.0) * WEIGHTS[key] * 5.0, 4),
                "rationale": note or f"Upstream assessment supplied {raw[key]}/5; no criterion-specific rationale was provided.",
            }
        ranked.append({
            "style_id": style_id,
            "name": style["name"],
            "score_0_to_5": score,
            "criteria": criterion_results,
            "selection_notes": raw.get("notes", {}).get("overall") if raw.get("notes") else None,
        })

    ranked.sort(key=lambda item: (-item["score_0_to_5"], STYLES[item["style_id"]]["readability_risk"], item["style_id"]))
    requested = data.get("requested_style")
    if requested:
        primary_id = requested
        selection_reason = "User explicitly selected this style; DDE preserves the requested style and uses the scorecard for refinement, as required by MASTER DESIGN SYSTEM V1.0."
        primary_source = "user_override"
    else:
        primary_id = ranked[0]["style_id"]
        selection_reason = "Highest weighted score among the ten registered styles."
        primary_source = "dde_score"
        if len(ranked) > 1 and ranked[0]["score_0_to_5"] - ranked[1]["score_0_to_5"] < 0.4:
            # The sort already uses lower readability risk as the deterministic tie-breaker.
            selection_reason += " The top scores are within 0.4/5; the lower-risk style is preferred for readability and lower delivery risk."

    ranked_by_id = {item["style_id"]: item for item in ranked}
    primary_score = ranked_by_id[primary_id]["score_0_to_5"]
    secondary_id = None
    secondary_reason = None
    if data.get("allow_secondary", False) and not requested and len(ranked) > 1:
        for candidate in ranked:
            cid = candidate["style_id"]
            if cid == primary_id:
                continue
            gap = abs(primary_score - candidate["score_0_to_5"])
            if gap < 0.4 and cid in STYLES[primary_id]["secondary_compatible"]:
                secondary_id = cid
                secondary_reason = f"Optional accent only: compatible style and score gap {gap:.2f}/5 is below 0.4. Use only for a clearly bounded segment; do not blend conflicting visual grammars."
                break

    confidence, missing_fields = _confidence(data)
    assumptions = list(data.get("assumptions", []))
    if not data.get("delivery_context"):
        assumptions.append("delivery_context missing: assumed 16:9 presentation baseline; verify if target output differs.")
    if not data.get("purpose"):
        assumptions.append("purpose missing: selection confidence reduced; purpose must be confirmed before detailed slide design.")
    if not data.get("audience"):
        assumptions.append("audience missing: use neutral audience assumptions; do not infer age, role or expertise.")

    primary_style = STYLES[primary_id]
    brief = {
        "schema_version": "1.0",
        "engine": "SLIDEFORGE DDE Engine",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "project": {
            "project_title": data.get("project_title") or data["topic"],
            "topic": data["topic"],
            "purpose": data.get("purpose"),
            "audience": data.get("audience"),
            "delivery_context": data.get("delivery_context") or "16:9 presentation (assumed)",
            "language": data.get("language") or "vi-VN (assumed from project context)",
            "aspect_ratio": data.get("aspect_ratio") or "16:9",
        },
        "design_decision": {
            "scoring_formula": "sum((criterion_score / 5) * criterion_weight * 5)",
            "weights": WEIGHTS,
            "all_style_scores": ranked,
            "primary_style": {
                "style_id": primary_id,
                "name": primary_style["name"],
                "selection_source": primary_source,
                "score_0_to_5": primary_score,
                "selection_rationale": selection_reason,
            },
            "secondary_style": ({
                "style_id": secondary_id,
                "name": STYLES[secondary_id]["name"],
                "selection_rationale": secondary_reason,
            } if secondary_id else None),
            "confidence": confidence,
            "missing_fields": missing_fields,
        },
        "design_tokens": {
            "palette": primary_style["palette"],
            "font_pair": primary_style["fonts"],
            "spacing": "4 / 8 / 12 / 16 / 24 / 32 / 48 pt",
            "canvas": data.get("aspect_ratio") or "16:9",
            "safe_area": "5–7% each edge",
            "grid": "12 logical columns; 2–3% gutter",
            "typography_reference": {"display": "34–52 pt", "slide_title": "26–34 pt", "section_title": "17–23 pt", "body": "16–21 pt", "caption": "10–13 pt", "data_label": "12–16 pt"},
        },
        "style_guidance": {
            "use_cases": primary_style["use_cases"],
            "content_affinity": primary_style["content_affinity"],
            "anti_patterns": primary_style["anti_patterns"],
            "motion_policy": primary_style["motion"],
        },
        "narrative_plan": data.get("narrative_plan", []),
        "slide_plan": data.get("slide_plan", []),
        "image_direction": data.get("image_direction", "Not specified; choose only assets with a clear explanatory, evidential, contextual or narrative role."),
        "motion_policy": {
            "requested_profile": data.get("motion_profile", "M1 Subtle (default; confirm against delivery context)"),
            "style_guidance": primary_style["motion"],
            "verification_default": "V0 – Concept only until implementation evidence exists.",
        },
        "brand_constraints": data.get("brand_constraints") or {},
        "assumptions": assumptions,
        "risk_flags": data.get("risk_flags", []),
        "implementation_status": {
            "dde_scoring": "implemented",
            "style_registry": "implemented",
            "layout_registry": "implemented_v1.0",
            "layout_selection_engine": "implemented_v1.0",
            "layout_variation_engine": "implemented_v1.0",
            "motion_planner": "not_implemented_in_phase_02_6_step_1",
            "pptx_runtime_verification": "not_performed",
        },
    }
    return brief
