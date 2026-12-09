"""Deterministic motion planning. Plans are metadata, never proof of runtime playback."""
from __future__ import annotations
from copy import deepcopy
from typing import Any

VERIFICATION_LEVELS = {"V0": "concept_only", "V1": "xml_declared", "V2": "rendered_inspected", "V3": "runtime_verified", "V4": "cross_version_verified"}
TRANSITIONS = {"fade", "push", "cut", "morph"}
ANIMATION_KINDS = {"entrance", "emphasis", "exit"}

class MotionValidationError(ValueError): pass


def _number(v, name, lo=None, hi=None):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise MotionValidationError(f"{name} must be numeric")
    if lo is not None and v < lo or hi is not None and v > hi:
        raise MotionValidationError(f"{name} outside allowed range")


def validate_deck(slides: list[dict[str, Any]]) -> None:
    if not isinstance(slides, list) or not slides:
        raise MotionValidationError("slides must be a non-empty list")
    seen = set()
    for i, slide in enumerate(slides):
        if not isinstance(slide, dict): raise MotionValidationError(f"slides[{i}] must be an object")
        sid = slide.get("slide_id", f"slide-{i+1}")
        if not isinstance(sid, str) or not sid.strip() or sid in seen: raise MotionValidationError(f"invalid or duplicate slide_id: {sid}")
        seen.add(sid)
        objects = slide.get("objects", [])
        if not isinstance(objects, list): raise MotionValidationError(f"{sid}.objects must be a list")
        ids = set()
        for j, obj in enumerate(objects):
            if not isinstance(obj, dict): raise MotionValidationError(f"{sid}.objects[{j}] must be an object")
            oid, typ = obj.get("object_id"), obj.get("object_type")
            if not isinstance(oid, str) or not oid.strip() or oid in ids: raise MotionValidationError(f"{sid}: object IDs must be non-empty and unique")
            ids.add(oid)
            if not isinstance(typ, str) or not typ.strip(): raise MotionValidationError(f"{sid}.{oid}.object_type is required")
            bounds = obj.get("bounds")
            if not isinstance(bounds, dict) or not all(k in bounds for k in ("x", "y", "w", "h")): raise MotionValidationError(f"{sid}.{oid}.bounds requires x,y,w,h")
            for k in ("x", "y", "w", "h"): _number(bounds[k], f"{sid}.{oid}.bounds.{k}", 0, 1)
            if bounds["w"] <= 0 or bounds["h"] <= 0 or bounds["x"] + bounds["w"] > 1.000001 or bounds["y"] + bounds["h"] > 1.000001:
                raise MotionValidationError(f"{sid}.{oid}.bounds must fit normalized canvas")
            if "state" in obj and not isinstance(obj["state"], dict): raise MotionValidationError(f"{sid}.{oid}.state must be an object")


def _morph_pair(previous: dict, current: dict) -> dict:
    p = {o["object_id"]: o for o in previous.get("objects", [])}
    c = {o["object_id"]: o for o in current.get("objects", [])}
    matches, rejected = [], []
    for oid in sorted(p.keys() & c.keys()):
        a, b = p[oid], c[oid]
        if a["object_type"] != b["object_type"]:
            rejected.append({"object_id": oid, "reason": "object_type_changed"}); continue
        matches.append({"object_id": oid, "object_type": a["object_type"],
                        "from": {"bounds": deepcopy(a["bounds"]), "state": deepcopy(a.get("state", {}))},
                        "to": {"bounds": deepcopy(b["bounds"]), "state": deepcopy(b.get("state", {}))},
                        "changes": _changes(a, b)})
    return {"matches": matches, "rejected": rejected, "eligible": bool(matches)}


def _changes(a, b):
    changed = [k for k in ("x", "y", "w", "h") if abs(a["bounds"][k] - b["bounds"][k]) > 0.0001]
    if a.get("state", {}) != b.get("state", {}): changed.append("state")
    return changed


class MorphPlanner:
    def plan_pair(self, previous: dict, current: dict) -> dict:
        result = _morph_pair(previous, current)
        return {"eligible": result["eligible"], "object_transforms": result["matches"], "rejected_matches": result["rejected"],
                "reason": "stable object_id and object_type found on both slides" if result["eligible"] else "no compatible persistent object identity; Morph not recommended"}


class TransitionPlanner:
    def plan(self, previous: dict, current: dict, morph: dict, profile: str = "M1") -> dict:
        requested = current.get("transition_preference")
        if requested is not None and requested not in TRANSITIONS: raise MotionValidationError(f"unsupported transition: {requested}")
        if requested == "morph" and morph["eligible"]:
            effect, reason = "morph", "explicit request and compatible persistent objects"
        elif requested == "morph":
            effect, reason = "fade", "Morph request downgraded: no compatible object continuity"
        elif requested in ("fade", "push", "cut"):
            effect, reason = requested, "explicit supported transition request"
        elif morph["eligible"] and current.get("morph_compatible", True):
            effect, reason = "morph", "compatible persistent objects allow a continuity transition"
        elif current.get("intent") in ("chapter", "chapter_divider", "section_transition"):
            effect, reason = "push", "linear chapter change"
        elif current.get("same_scene") is True:
            effect, reason = "cut", "same-scene hard edit requested by slide metadata"
        else:
            effect, reason = "fade", "safe default for a content change without Morph continuity"
        if effect == "morph" and current.get("morph_compatible") is False:
            effect, reason = "fade", "Morph incompatibility flag; fallback to Fade"
        duration = {"fade": 0.45, "push": 0.55, "cut": 0.0, "morph": 0.7}[effect]
        if profile in ("M0", "M1"): duration = min(duration, 0.55)
        direction = current.get("transition_direction", "left" if effect == "push" else "none")
        if effect != "push": direction = "none"
        elif direction not in ("left", "right", "up", "down"): raise MotionValidationError("transition_direction must be left/right/up/down")
        return {"effect": effect, "duration_seconds": duration, "direction": direction, "fallback": "fade" if effect == "morph" else "cut", "reason": reason}


class AnimationPlanner:
    def plan(self, slide: dict) -> dict:
        objects = slide.get("objects", [])
        explicit = slide.get("animations")
        events = []
        if explicit is not None:
            if not isinstance(explicit, list): raise MotionValidationError("animations must be a list")
            for idx, event in enumerate(explicit):
                if not isinstance(event, dict): raise MotionValidationError("animation event must be an object")
                oid, kind = event.get("object_id"), event.get("kind")
                if oid not in {o["object_id"] for o in objects}: raise MotionValidationError(f"animation references unknown object_id: {oid}")
                if kind not in ANIMATION_KINDS: raise MotionValidationError(f"unsupported animation kind: {kind}")
                start = event.get("start_seconds", idx * 0.18); duration = event.get("duration_seconds", 0.35)
                _number(start, "start_seconds", 0, 120); _number(duration, "duration_seconds", 0.05, 10)
                events.append({"event_id": event.get("event_id", f"{slide.get('slide_id','slide')}-anim-{idx+1}"), "object_id": oid, "kind": kind,
                               "effect": event.get("effect", "fade" if kind != "emphasis" else "pulse"),
                               "start_seconds": float(start), "duration_seconds": float(duration), "order": idx+1})
        else:
            for idx, obj in enumerate(objects):
                role = obj.get("role", "content")
                kind = "entrance" if idx < len(objects) else "emphasis"
                events.append({"event_id": f"{slide.get('slide_id','slide')}-anim-{idx+1}", "object_id": obj["object_id"], "kind": kind,
                               "effect": "fade", "start_seconds": round(idx * 0.16, 2), "duration_seconds": 0.35, "order": idx+1, "role": role})
        events.sort(key=lambda x: (x["start_seconds"], x["order"]))
        # Enforce a maximum of two concurrent events by shifting later events forward.
        for i, event in enumerate(events):
            while sum(1 for prior in events[:i] if prior["start_seconds"] < event["start_seconds"] + event["duration_seconds"] and prior["start_seconds"] + prior["duration_seconds"] > event["start_seconds"]) >= 2:
                event["start_seconds"] = round(event["start_seconds"] + 0.12, 2)
        return {"events": events, "max_concurrent_events": 2, "total_duration_seconds": round(max((e["start_seconds"] + e["duration_seconds"] for e in events), default=0), 2)}


class MotionValidator:
    def validate(self, motion_map: dict) -> dict:
        errors, warnings = [], []
        if not isinstance(motion_map, dict): raise MotionValidationError("Motion Map must be an object")
        if motion_map.get("verification_level") not in VERIFICATION_LEVELS: errors.append("verification_level must be V0..V4")
        slides = motion_map.get("slides")
        if not isinstance(slides, list) or not slides: errors.append("slides must be a non-empty list")
        else:
            try: validate_deck([x["source"] for x in slides])
            except (MotionValidationError, KeyError) as e: errors.append(str(e))
            for item in slides:
                for ev in item.get("animations", {}).get("events", []):
                    if ev.get("kind") not in ANIMATION_KINDS: errors.append(f"invalid animation kind in {item.get('slide_id')}")
        if motion_map.get("verification_level", "V0") != "V0":
            warnings.append("Verification level above V0 must be backed by corresponding external evidence; planner cannot self-certify it.")
        if motion_map.get("runtime_status") != "not_tested": errors.append("runtime_status must remain not_tested until a real presentation is executed")
        return {"valid": not errors, "errors": errors, "warnings": warnings}


class MotionPlanner:
    def __init__(self):
        self.morph = MorphPlanner(); self.transitions = TransitionPlanner(); self.animations = AnimationPlanner(); self.validator = MotionValidator()

    def build(self, slides: list[dict], *, design_brief: dict | None = None, layout_registry=None, motion_profile: str | None = None) -> dict:
        validate_deck(slides)
        if design_brief is not None:
            decision = design_brief.get("design_decision", {})
            if not isinstance(decision, dict) or not isinstance(decision.get("primary_style"), dict): raise MotionValidationError("Design Brief missing design_decision.primary_style")
            if motion_profile is None: motion_profile = str(design_brief.get("motion_policy", {}).get("requested_profile", "M1"))[:2]
        profile = motion_profile or "M1"
        if profile not in ("M0", "M1", "M2", "M3"): profile = "M1"
        planned = []
        for idx, slide in enumerate(slides):
            source = deepcopy(slide); source.setdefault("slide_id", f"slide-{idx+1}")
            if idx == 0:
                transition = {"effect": "cut", "duration_seconds": 0.0, "direction": "none", "fallback": "cut", "reason": "first slide has no incoming transition"}
                morph = {"eligible": False, "object_transforms": [], "rejected_matches": [], "reason": "no previous slide"}
            else:
                prev = planned[-1]["source"]
                morph = self.morph.plan_pair(prev, source)
                transition = self.transitions.plan(prev, source, morph, profile)
                if layout_registry is not None:
                    # Registry compatibility is advisory; absence or unknown IDs never fabricates Morph eligibility.
                    lid = source.get("layout_id")
                    if lid:
                        layout = layout_registry.get(lid)
                        if layout.get("morph_support") == "none" and transition["effect"] == "morph":
                            transition.update(effect="fade", duration_seconds=0.45, direction="none", reason="layout registry marks Morph unsupported; Fade fallback")
            animations = self.animations.plan(source)
            planned.append({"slide_id": source["slide_id"], "source": source, "incoming_transition": transition, "morph": morph, "animations": animations})
        result = {"schema_version": "1.0", "planner": "SLIDEFORGE Motion Planner V1.0", "motion_profile": profile,
                  "verification_level": "V0", "runtime_status": "not_tested", "design_style": (design_brief or {}).get("design_decision", {}).get("primary_style", {}).get("style_id"),
                  "slide_count": len(planned), "slides": planned,
                  "sequence_summary": {"morph_transition_count": sum(x["incoming_transition"]["effect"] == "morph" for x in planned),
                                       "fallback_transition_count": sum("fallback" in x["incoming_transition"] for x in planned),
                                       "animation_event_count": sum(len(x["animations"]["events"]) for x in planned)},
                  "verification_note": "This is a motion plan only. No PPTX was generated and no PowerPoint runtime playback was tested."}
        result["validation"] = self.validator.validate(result)
        if not result["validation"]["valid"]: raise MotionValidationError(f"generated Motion Map failed validation: {result['validation']['errors']}")
        return result
