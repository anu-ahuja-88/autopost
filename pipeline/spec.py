"""Validate a run's spec.json before anything is rendered.

    python -m pipeline.spec <runDir>     exit 0 and prints {"ok": true} when the spec can be built
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from . import history
from .common import TEMPLATES, load_config, read_json
from .lint import check_attr, check_caption, check_html, check_text, strip_tags

CANVAS_STYLES = ["Synthwave Sunset", "Aurora", "Particle Galaxy", "Lava Lamp", "Topographic Map", "Isometric City",
                 "Code Rain", "Paper Layers", "Wireframe Globe", "Kinetic Type"]


THEMES = json.loads((TEMPLATES / "shared" / "themes.json").read_text(encoding="utf-8"))


def _s(n: int) -> dict[str, Any]:
    return {"type": "string", "minLength": 1, "maxLength": n}


UI = {
    "open": {},
    "type": {"text": _s(220)},
    "styles": {"pick": {"type": "integer", "minimum": 0, "maximum": 2}, "chip": _s(30),
               "cards": {"type": "array", "minItems": 3, "maxItems": 3, "items": {
                   "type": "object", "required": ["bg", "fg", "font", "head", "label"], "additionalProperties": False,
                   "properties": {"bg": _s(40), "fg": _s(40), "font": _s(60), "head": _s(60), "label": _s(14)}}}},
    "code": {"ask": _s(70), "file": _s(24), "lines": {"type": "array", "minItems": 3, "maxItems": 10, "items": {"type": "string", "maxLength": 48}}},
    "phone": {"site": _s(6000)},
    "edit": {"site": _s(6000), "asks": {"type": "array", "minItems": 1, "maxItems": 3, "items": _s(28)}},
    "drop": {"title": _s(24), "file": _s(24), "url": _s(40)},
    "canvas": {"style": {"enum": CANVAS_STYLES}, "title": _s(24), "ask": _s(60), "rec": _s(200)},
}
UI_REQUIRED = {"type": ["text"], "styles": ["pick", "chip", "cards"], "code": ["ask", "file", "lines"], "phone": ["site"],
               "edit": ["site", "asks"], "drop": ["title", "file", "url"], "canvas": ["style", "title"]}

UI_SCHEMA = {"oneOf": [{
    "type": "object", "additionalProperties": False, "required": ["type", *UI_REQUIRED.get(t, [])],
    "properties": {"type": {"const": t}, **props},
} for t, props in UI.items()]}

LISTREEL = {
    "type": "object", "additionalProperties": False,
    "required": ["head", "sub", "items", "grid", "endHead", "ctaA", "ctaC", "ask"],
    "properties": {
        "kicker": _s(30), "head": _s(90), "sub": _s(90), "note": _s(20),
        "step": {"type": "number", "minimum": 1.2, "maximum": 2.2},
        "fonts": {"type": "array", "maxItems": 6, "items": {"type": "string", "pattern": "^[A-Za-z0-9 ]{2,40}$"}},
        "items": {"type": "array", "minItems": 4, "maxItems": 10, "items": {
            "type": "object", "required": ["name", "html"], "additionalProperties": False,
            "properties": {"name": _s(22), "html": _s(7000)}}},
        "grid": {"type": "array", "minItems": 4, "maxItems": 4, "items": {"type": "integer", "minimum": 0}},
        "endHead": _s(90), "ctaA": _s(90), "ctaC": _s(90),
        "ask": _s(60),  # a comment question on the end card, e.g. "Which one would you pick? Comment the number."
        "theme": {"enum": list(THEMES["listreel"])},
    },
}

HOWTO = {
    "type": "object", "additionalProperties": False,
    "required": ["kicker", "title", "easy", "greeting", "keyword", "ctaSub", "ask", "steps", "voiceover"],
    "properties": {
        "kicker": _s(40), "title": _s(110), "easy": _s(50), "greeting": _s(40),
        "ctaTop": _s(20), "keyword": {"type": "string", "pattern": "^[A-Z0-9]{2,8}$"}, "ctaSub": _s(60),
        "ask": _s(60),  # a comment question on the final card
        "theme": {"enum": list(THEMES["howto"])},
        "steps": {"type": "array", "minItems": 3, "maxItems": 7, "items": {
            "type": "object", "required": ["head", "accent", "ui"], "additionalProperties": False,
            "properties": {"head": _s(22), "accent": _s(18), "ui": UI_SCHEMA}}},
        "voiceover": {"type": "object", "required": ["lines"], "additionalProperties": False, "properties": {
            # Kokoro voice (e.g. bm_george, the default) or an Edge voice (e.g. en-NZ-MitchellNeural).
            "voice": {"type": "string", "pattern": "^([ab][fm]_[a-z]+|[a-z]{2}-[A-Z]{2}-[A-Za-z]+Neural)$"},
            "speed": {"type": "number", "minimum": 0.8, "maximum": 1.3},
            "rate": {"type": "string", "pattern": "^[+-][0-9]{1,2}%$"},
            "lines": {"type": "object", "additionalProperties": False,
                      "required": ["title", "easy", "steps", "recap", "save", "cta"],
                      "properties": {"title": _s(90), "easy": _s(60), "recap": _s(40), "save": _s(60), "cta": _s(80),
                                     "steps": {"type": "array", "items": _s(110)}}}}},
    },
}

_num = {"type": "number"}
_note = {"note": _s(16)}
STORY_UI = {
    "hook": {"big": _s(14), "label": _s(30), **_note},
    "gauge": {"from": _num, "to": _num, "unit": _s(6), "prefix": _s(3), "suffix": _s(6), "dp": {"type": "integer", "minimum": 0, "maximum": 1},
              "label": _s(30), "pctFrom": {"type": "number", "minimum": 0, "maximum": 1},
              "pctTo": {"type": "number", "minimum": 0, "maximum": 1}, **_note},
    "chat": {"text": _s(180), "label": _s(20), **_note},
    "counter": {"to": {"type": "integer", "minimum": 1, "maximum": 99999}, "label": _s(30), "prefix": _s(3), "suffix": _s(6), **_note},
    "list": {"title": _s(32), "items": {"type": "array", "minItems": 3, "maxItems": 6, "items": {
                 "type": "object", "required": ["label", "tone"], "additionalProperties": False,
                 "properties": {"label": _s(24), "badge": _s(14), "tone": {"enum": ["bad", "good", "neutral"]}}}},
             "flip": {"type": "object", "required": ["badge"], "additionalProperties": False, "properties": {"badge": _s(14)}}, **_note},
    "compare": {"left": {"type": "object", "required": ["label", "value"], "additionalProperties": False,
                         "properties": {"label": _s(20), "value": _s(10)}},
                "right": {"type": "object", "required": ["label", "value"], "additionalProperties": False,
                          "properties": {"label": _s(20), "value": _s(10)}}, **_note},
    "big": {"text": _s(60)},
    "cta": {"save": _s(34), "top": _s(16), "pill": _s(14)},
}
STORY_UI_REQUIRED = {"hook": ["big"], "gauge": ["from", "to", "label"], "chat": ["text"], "counter": ["to", "label"],
                     "list": ["title", "items"], "compare": ["left", "right"], "big": ["text"], "cta": ["save"]}
STORY = {
    "type": "object", "additionalProperties": False, "required": ["scenes", "ask"],
    "properties": {
        "theme": {"enum": list(THEMES["story"])},
        "ask": _s(60),
        "voice": {"type": "string", "pattern": "^([ab][fm]_[a-z]+|[a-z]{2}-[A-Z]{2}-[A-Za-z]+Neural)$"},
        "speed": {"type": "number", "minimum": 0.9, "maximum": 1.4},
        "scenes": {"type": "array", "minItems": 5, "maxItems": 14, "items": {
            "type": "object", "required": ["line", "chip", "mood", "ui"], "additionalProperties": False,
            "properties": {
                "line": _s(140), "chip": {"type": "string", "pattern": "^[A-Z0-9 $%.+x-]{2,16}$"},
                "mood": {"enum": ["warm", "good", "cool"]},
                "ui": {"oneOf": [{"type": "object", "additionalProperties": False,
                                  "required": ["type", *STORY_UI_REQUIRED[t]],
                                  "properties": {"type": {"const": t}, **props}} for t, props in STORY_UI.items()]}}}},
    },
}

SPEC = {
    "type": "object", "additionalProperties": False,
    "required": ["template", "topic", "topic_key", "source", "caption"],
    "properties": {
        "template": {"enum": ["listreel", "howto", "story"]},
        "topic": _s(120),
        "topic_key": {"type": "string", "pattern": "^[a-z0-9][a-z0-9-]{2,59}$"},
        "source": {"type": "object", "required": ["type", "why"], "additionalProperties": False, "properties": {
            "type": {"enum": ["signal", "evergreen", "own", "bank"]}, "url": {"type": "string"}, "why": _s(300),
            "idea_id": {"type": "string", "pattern": "^i[0-9]{4}$"}}},
        "caption": _s(2200),
        "listreel": LISTREEL,
        "howto": HOWTO,
        "story": STORY,
    },
    # exactly one template block, matching `template`
    "allOf": [{"if": {"properties": {"template": {"const": t}}},
               "then": {"required": [t], "not": {"anyOf": [{"required": [o]} for o in ("listreel", "howto", "story") if o != t]}}}
              for t in ("listreel", "howto", "story")],
}


def _schema_problems(spec: dict[str, Any]) -> list[str]:
    errors = sorted(Draft202012Validator(SPEC).iter_errors(spec), key=lambda e: list(e.absolute_path))
    out = []
    for e in errors:
        path = "/".join(str(p) for p in e.absolute_path) or "(root)"
        if e.validator == "oneOf":  # report the closest ui branch instead of the generic oneOf message
            ui_type = e.instance.get("type") if isinstance(e.instance, dict) else None
            names = list(STORY_UI) if path.startswith("story") else list(UI)
            ctx = [c for c in e.context if c.relative_schema_path and names[c.relative_schema_path[0]] == ui_type]
            out += [f"{path}/{'/'.join(map(str, c.relative_path)) or ''}: {c.message}" for c in ctx] or [f"{path}: unknown ui type {ui_type!r}"]
        else:
            out.append(f"{path}: {e.message}")
    return out


# Where each string ends up decides how it's checked:
#  TEXT_ONLY  inserted as escaped text / spoken / metadata -> wording rules only
#  ATTR       inserted inside style="..."                   -> wording rules + plain-token check
#  otherwise  inserted as raw HTML                          -> wording rules + HTML allowlist
TEXT_ONLY = re.compile(r"^(topic|topic_key|caption|source/.*|howto/voiceover/.*|howto/steps/\d+/ui/(text|lines/\d+|type|style)"
                       r"|story/(?!scenes/\d+/ui/text$).*)$")  # story escapes everything except a `big` scene's text
ATTR = re.compile(r"^(listreel/fonts/\d+|howto/steps/\d+/ui/cards/\d+/(bg|fg|font))$")


def _strings(node: Any, path: str = ""):
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, dict):
        for k, v in node.items():
            yield from _strings(v, f"{path}/{k}" if path else k)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _strings(v, f"{path}/{i}")


def _field_problems(spec: dict[str, Any], rules: dict[str, Any]) -> list[str]:
    problems = []
    for path, value in _strings(spec):
        if path == "caption":
            continue  # check_caption covers it
        if TEXT_ONLY.match(path):
            problems += check_text(value, rules, path)
        elif ATTR.match(path):
            problems += check_text(value, rules, path) + check_attr(value, path)
        else:
            problems += check_text(strip_tags(value), rules, path) + check_html(value, path)
    return problems


KEYWORD_ASK = re.compile(r"\b[Cc]omment\s+[A-Z]{3,}\b")


def _ask_problems(ask: str, path: str, rules: dict[str, Any]) -> list[str]:
    """The end-card comment prompt must invite a real reply, never a DM keyword while auto-DM is off."""
    text = strip_tags(ask)
    if not rules.get("auto_dm") and KEYWORD_ASK.search(text):
        return [f"{path}: comment-keyword ask while auto-DM is off; ask a real question instead"]
    if "?" not in text and "comment" not in text.lower():
        return [f"{path}: must be a question or ask for a comment"]
    return []


def _listreel_problems(lr: dict[str, Any], rules: dict[str, Any]) -> list[str]:
    n = len(lr["items"])
    problems = [f"listreel/grid: index {g} out of range" for g in lr["grid"] if g >= n]
    problems += _ask_problems(lr["ask"], "listreel/ask", rules)
    end = 0.8 + lr.get("step", 1.5) * n + 4.7
    if not rules["min_seconds"] <= end <= rules["max_seconds"]:
        problems.append(f"listreel: runs {end:.1f}s, outside {rules['min_seconds']}-{rules['max_seconds']}s")
    if not rules.get("auto_dm") and "comment" in strip_tags(lr["ctaA"]).lower():
        problems.append("listreel/ctaA: comment-keyword CTA while auto-DM is off")
    return problems


def _howto_problems(h: dict[str, Any], rules: dict[str, Any]) -> list[str]:
    lines = h["voiceover"]["lines"]
    problems = _ask_problems(h["ask"], "howto/ask", rules)
    if len(lines["steps"]) != len(h["steps"]):
        problems.append(f"howto/voiceover: {len(lines['steps'])} step lines for {len(h['steps'])} steps")
    if not rules.get("auto_dm") and h.get("ctaTop", "Comment").strip().lower().startswith("comment"):
        problems.append("howto/ctaTop: comment-keyword CTA while auto-DM is off (set ctaTop, e.g. 'Follow for')")
    return problems


def _story_problems(st: dict[str, Any], rules: dict[str, Any]) -> list[str]:
    problems = _ask_problems(st["ask"], "story/ask", rules)
    types = [sc["ui"]["type"] for sc in st["scenes"]]
    if types[-1] != "cta":
        problems.append("story/scenes: the last scene must be a cta scene")
    if "cta" in types[:-1]:
        problems.append("story/scenes: only the last scene can be a cta scene")
    return problems


def validate(spec: dict[str, Any], config: dict[str, Any], records: list[dict[str, Any]] | None = None) -> list[str]:
    problems = _schema_problems(spec)
    if problems:
        return problems
    rules = config["rules"]
    problems += check_caption(spec["caption"], rules)
    problems += _field_problems(spec, rules)
    if spec["template"] == "listreel":
        problems += _listreel_problems(spec["listreel"], rules)
    elif spec["template"] == "story":
        problems += _story_problems(spec["story"], rules)
    else:
        problems += _howto_problems(spec["howto"], rules)
    rep = history.find_repeat(spec["topic"], spec["topic_key"], history.load() if records is None else records,
                              rules["no_repeat_days"])
    if rep:
        problems.append(f"topic repeats the {rep['date']} post {rep.get('topic')!r}")
    return problems


def main(run_dir: str) -> int:
    spec = read_json(Path(run_dir) / "spec.json")
    if spec is None:
        print(json.dumps({"ok": False, "problems": ["spec.json not found"]}))
        return 1
    problems = validate(spec, load_config())
    print(json.dumps({"ok": not problems, "problems": problems}, indent=2))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
