import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pipeline import history, ideas  # noqa: E402
from pipeline.common import load_config  # noqa: E402

ITEM_HTML = '<div style="position:absolute; inset:0; background:#f6f3ee; font-family:Inter">Southerly</div>'


@pytest.fixture(autouse=True)
def _no_real_posted_list(tmp_path, monkeypatch):
    """history.save() also writes POSTED.md; keep tests off the real one."""
    monkeypatch.setattr(history, "POSTED", tmp_path / "POSTED.md")
    monkeypatch.setattr(ideas, "IDEAS", tmp_path / "ideas.json")


@pytest.fixture()
def config():
    return load_config()


@pytest.fixture()
def listreel_spec():
    return copy.deepcopy({
        "template": "listreel", "topic": "8 logo styles for a fake café", "topic_key": "logos-fake-cafe",
        "source": {"type": "evergreen", "why": "always works"},
        "caption": "8 logo styles for one made-up café. One Claude prompt each.\n\n#claudeai #logodesign",
        "listreel": {
            "head": '8 <span class="hl">logos</span>', "sub": "One <b>Claude</b> prompt each", "note": "Fake café",
            "step": 1.6, "fonts": ["Inter"],
            "items": [{"name": f"Style {i}", "html": ITEM_HTML} for i in range(8)],
            "grid": [1, 3, 5, 7], "endHead": "Same café. 8 brands.", "ctaA": "Follow for<br/>one a day",
            "ctaC": "Southerly Coffee is made up.", "ask": "Which one would you pick? Comment the number.",
        },
    })


@pytest.fixture()
def howto_spec():
    steps = [{"head": "Open", "accent": "Claude", "ui": {"type": "open"}},
             {"head": "Paste the", "accent": "review", "ui": {"type": "type", "text": "Reply to this review politely."}},
             {"head": "Ask for", "accent": "changes", "ui": {"type": "code", "ask": "Shorter.", "file": "reply.txt",
                                                            "lines": ["Kia ora Sam,", "Thanks heaps.", "See you soon."]}}]
    return copy.deepcopy({
        "template": "howto", "topic": "How to reply to Google reviews with Claude", "topic_key": "reply-google-reviews",
        "source": {"type": "evergreen", "why": "small business pain"},
        "caption": "How to reply to Google reviews with Claude. Three steps.\n\n#claudeai",
        "howto": {
            "kicker": "A HOW-TO FOR BUSINESS OWNERS", "title": "How to reply<br/>to reviews with<br/><em>Claude</em>",
            "easy": "No <em>stress.</em>", "greeting": "What are we writing?", "ctaTop": "Follow for",
            "keyword": "DAILY", "ctaSub": "one of these every day", "ask": "What should we make next?", "steps": steps,
            "voiceover": {"lines": {"title": "How to reply to reviews with Claude.", "easy": "Three steps.",
                                    "steps": ["One. Open Claude.", "Two. Paste the review.", "Three. Ask for changes."],
                                    "recap": "That's it.", "save": "Save this.", "cta": "Follow for one a day."}},
        },
    })


@pytest.fixture()
def story_spec():
    return copy.deepcopy({
        "template": "story", "topic": "Claude finds forgotten software subscriptions", "topic_key": "story-subscriptions",
        "source": {"type": "own", "why": "test"},
        "caption": "Claude found the software subscriptions I forgot about.\n\n#claudeai #smallbusinessnz",
        "story": {
            "theme": "ember", "ask": "What should Claude audit next?",
            "scenes": [
                {"line": "My software bill dropped by a third.", "chip": "LEAKING", "mood": "warm",
                 "ui": {"type": "hook", "big": "-32%", "label": "monthly software", "note": "example"}},
                {"line": "Here's how.", "chip": "UNTESTED", "mood": "cool", "ui": {"type": "big", "text": "Here's <em>how.</em>"}},
                {"line": "Paste your statement.", "chip": "READING", "mood": "cool", "ui": {"type": "chat", "text": "List every subscription."}},
                {"line": "It found fourteen.", "chip": "14 FOUND", "mood": "warm", "ui": {"type": "counter", "to": 14, "label": "subscriptions"}},
                {"line": "Three I never use.", "chip": "3 UNUSED", "mood": "warm", "ui": {"type": "list", "title": "Subscriptions",
                 "items": [{"label": "Design app", "badge": "unused", "tone": "bad"}, {"label": "Email", "badge": "used", "tone": "good"},
                           {"label": "Storage", "badge": "used", "tone": "good"}], "flip": {"badge": "cancelled"}}},
                {"line": "Follow for one a day.", "chip": "SAVED", "mood": "good", "ui": {"type": "cta", "save": "Save this for later"}},
            ],
        },
    })
