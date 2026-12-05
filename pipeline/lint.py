"""Text rules for everything that goes public: captions and on-screen text.

Each check returns a list of human-readable problems; an empty list means it passes.
"""
from __future__ import annotations

import re
from typing import Any, Iterable

DASHES = ("—", "–")  # em dash, en dash
HASHTAG = re.compile(r"(?<!\w)#\w+")
TAG = re.compile(r"<[^>]+>")
IG_CAPTION_MAX = 2200

# Spec HTML is rendered in headless Chrome. Only inline markup, inline styles and inline SVG shapes are allowed:
# nothing that runs script, loads a resource, or navigates.
UNSAFE_HTML = re.compile(
    r"<\s*/?\s*(script|iframe|frame|object|embed|link|meta|base|style|img|image|video|audio|source|track|input|"
    r"form|button|a|use|foreignobject|portal|template|svg:script)\b"
    r"|\bon[a-z]+\s*="                      # event handlers
    r"|\b(?:src|href|xlink:href|srcdoc|action|formaction|poster|background)\s*="
    r"|javascript:|vbscript:|data:\s*text/html"
    r"|[a-z]+://"                           # any absolute URL
    r"|(?<![:/\w])//[a-z0-9.-]+\.[a-z]{2,}"  # protocol-relative URL (but not "// comment" text)
    r"|url\s*\(\s*['\"]?(?!data:image/)"    # url() other than inline images
    r"|@import|image-set\s*\(|expression\s*\("
    r"|\\",                                  # CSS/HTML escapes can hide any of the above
    re.IGNORECASE,
)
ATTR_UNSAFE = re.compile(r"[\"<>\\;{}]|url\s*\(|/\*", re.IGNORECASE)  # single quotes are fine inside style="..."


def strip_tags(html: str) -> str:
    return TAG.sub(" ", html)


def _term_hits(text: str, terms: Iterable[str]) -> list[str]:
    low = text.lower()
    return [t for t in terms if re.search(rf"(?<!\w){re.escape(t.lower())}(?!\w)", low)]


def check_text(text: str, rules: dict[str, Any], where: str) -> list[str]:
    problems = []
    if any(d in text for d in DASHES):
        problems.append(f"{where}: contains an em/en dash")
    for t in _term_hits(text, rules.get("banned_terms", [])):
        problems.append(f"{where}: banned term {t!r}")
    for t in _term_hits(text, rules.get("hype_words", [])):
        problems.append(f"{where}: hype word {t!r}")
    return problems


def check_caption(caption: str, rules: dict[str, Any]) -> list[str]:
    problems = check_text(caption, rules, "caption")
    if not caption.strip():
        problems.append("caption: empty")
    if len(caption) > IG_CAPTION_MAX:
        problems.append(f"caption: {len(caption)} chars (max {IG_CAPTION_MAX})")
    tags = HASHTAG.findall(caption)
    if len(tags) > rules.get("max_hashtags", 3):
        problems.append(f"caption: {len(tags)} hashtags (max {rules.get('max_hashtags', 3)})")
    if not rules.get("auto_dm", False) and re.search(r"\b[Cc]omment\s+[A-Z]{3,}\b", caption):
        problems.append("caption: asks for a comment keyword but auto-DM is off")
    return problems


def check_html(html: str, where: str) -> list[str]:
    m = UNSAFE_HTML.search(html)
    return [f"{where}: disallowed HTML ({m.group(0)!r}); inline markup, inline SVG shapes and data:image only"] if m else []


def check_attr(value: str, where: str) -> list[str]:
    """Values placed inside a style="..." attribute (colours, font stacks): plain tokens only."""
    m = ATTR_UNSAFE.search(value)
    return [f"{where}: {m.group(0)!r} not allowed in this field"] if m else []
