import json
import datetime as dt

from pipeline import history, lint, spec


def test_caption_rules(config):
    rules = config["rules"]
    assert lint.check_caption("Plain caption.\n\n#claudeai #ai", rules) == []
    assert any("dash" in p for p in lint.check_caption("Fast — really", rules))
    assert any("hashtags" in p for p in lint.check_caption("x #a #b #c #d", rules))
    assert any("banned" in p for p in lint.check_caption("Made at BNZ", rules))
    assert any("hype" in p for p in lint.check_caption("This is a game-changer", rules))
    assert any("auto-DM" in p for p in lint.check_caption("Comment SITE for the prompt", rules))
    assert lint.check_caption("Leave a comment below", rules) == []


def test_html_rules():
    assert lint.check_html('<div style="color:red">ok</div>', "x") == []
    assert lint.check_html('<div style="background:url(data:image/png;base64,AA)">', "x") == []
    assert lint.check_html('<div>// drawn to code</div><svg width="10"><path d="M0 0"/></svg>', "x") == []
    for bad in ("<script>alert(1)</script>", '<img src="a.png">', '<div onclick="x()">', "https://evil.example",
                "<div style=\"background:url('x.png')\">", "<style>@import 'x'</style>", '<svg><use href="#a"/></svg>',
                '<div style="background:u\\72l(x)">', "<a>link</a>", '<base target="x">', "see //evil.example.com",
                '<svg xmlns="http://www.w3.org/2000/svg"></svg>', '<foreignObject></foreignObject>'):
        assert lint.check_html(bad, "x"), bad


def test_attr_rules():
    assert lint.check_attr("'Playfair Display', serif", "x") == []
    assert lint.check_attr("#fff", "x") == []
    for bad in ('red" onload="x', "red;background:url(x)", "<b>", "a}b"):
        assert lint.check_attr(bad, "x"), bad


def test_valid_specs_pass(config, listreel_spec, howto_spec):
    assert spec.validate(listreel_spec, config, []) == []
    assert spec.validate(howto_spec, config, []) == []


def test_schema_errors_are_specific(config, listreel_spec, howto_spec):
    listreel_spec["listreel"]["items"] = listreel_spec["listreel"]["items"][:2]
    assert any("items" in p for p in spec.validate(listreel_spec, config, []))
    howto_spec["howto"]["steps"][1]["ui"] = {"type": "type"}
    probs = spec.validate(howto_spec, config, [])
    assert any("text" in p for p in probs), probs


def test_spec_rules(config, listreel_spec, howto_spec):
    listreel_spec["listreel"]["grid"] = [0, 1, 2, 9]
    assert any("out of range" in p for p in spec.validate(listreel_spec, config, []))
    howto_spec["howto"]["voiceover"]["lines"]["steps"].pop()
    assert any("step lines" in p for p in spec.validate(howto_spec, config, []))


def test_comment_cta_blocked_without_auto_dm(config, howto_spec):
    howto_spec["howto"]["ctaTop"] = "Comment"
    assert any("auto-DM" in p for p in spec.validate(howto_spec, config, []))


def test_unsafe_item_html_blocked(config, listreel_spec):
    listreel_spec["listreel"]["items"][0]["html"] = "<script>fetch('x')</script>"
    assert any("disallowed HTML" in p for p in spec.validate(listreel_spec, config, []))


def test_repeat_detection(config, listreel_spec):
    today = dt.date.today()
    recent = [{"date": (today - dt.timedelta(days=2)).isoformat(), "topic": "8 logo styles for one fake café",
               "topic_key": "other", "published": True}]
    assert any("repeats" in p for p in spec.validate(listreel_spec, config, recent))
    old = [{**recent[0], "date": (today - dt.timedelta(days=400)).isoformat()}]
    assert any("repeats" in p for p in spec.validate(listreel_spec, config, old))
    unpublished = [{**recent[0], "published": False}]
    assert spec.validate(listreel_spec, config, unpublished) == []


def test_similarity():
    assert history.similarity("8 logo styles for a café", "Eight logo styles for one café") >= 0.6
    assert history.similarity("How to chase an invoice", "10 animation styles") == 0


def test_every_field_is_checked(config, howto_spec, listreel_spec):
    howto_spec["howto"]["steps"][2]["ui"]["ask"] = "Ask about BNZ"
    assert any("steps/2/ui/ask" in p and "banned" in p for p in spec.validate(howto_spec, config, []))
    howto_spec["howto"]["steps"][2]["ui"]["ask"] = "<img src=x>"
    assert any("disallowed HTML" in p for p in spec.validate(howto_spec, config, []))
    listreel_spec["listreel"]["fonts"] = ["Inter'; }</style><script>"]
    assert spec.validate(listreel_spec, config, [])


def test_code_lines_and_typed_text_may_contain_markup(config, howto_spec):
    howto_spec["howto"]["steps"][2]["ui"]["lines"] = ["<!doctype html>", "<script src=app.js></script>", ""]
    howto_spec["howto"]["steps"][1]["ui"]["text"] = "Make me a <div> layout"
    assert spec.validate(howto_spec, config, []) == []


def test_removed_free_form_fields(config, listreel_spec):
    listreel_spec["listreel"]["css"] = "body{}"
    assert spec.validate(listreel_spec, config, [])


def test_ask_is_required_and_must_invite_a_comment(config, listreel_spec):
    listreel_spec["listreel"].pop("ask")
    assert any("ask" in p for p in spec.validate(listreel_spec, config, []))
    listreel_spec["listreel"]["ask"] = "Thanks for watching."
    assert any("ask" in p and "question" in p for p in spec.validate(listreel_spec, config, []))
    listreel_spec["listreel"]["ask"] = "Comment LOGO for the prompts"
    assert any("keyword" in p for p in spec.validate(listreel_spec, config, []))
    listreel_spec["listreel"]["ask"] = "Which one would you pick? Comment the number."
    assert spec.validate(listreel_spec, config, []) == []


def test_theme_must_exist_for_the_template(config, listreel_spec):
    listreel_spec["listreel"]["theme"] = "ocean"
    assert spec.validate(listreel_spec, config, []) == []
    listreel_spec["listreel"]["theme"] = "latte"  # a howto theme
    assert spec.validate(listreel_spec, config, []) != []


def test_story_spec_is_valid(config, story_spec):
    assert spec.validate(story_spec, config, []) == []


def test_story_needs_cta_last_and_only_its_own_block(config, story_spec):
    story_spec["story"]["scenes"].append(dict(story_spec["story"]["scenes"][0]))
    assert any("last scene must be a cta" in p for p in spec.validate(story_spec, config, []))


def test_story_rejects_unknown_scene_type_and_extra_template_block(config, story_spec, listreel_spec):
    bad = json.loads(json.dumps(story_spec))
    bad["story"]["scenes"][1]["ui"] = {"type": "explode", "text": "x"}
    assert any("unknown ui type" in p for p in spec.validate(bad, config, []))
    both = {**story_spec, "listreel": listreel_spec["listreel"]}
    assert spec.validate(both, config, []) != []


def test_story_chat_text_is_text_only_but_big_allows_em(config, story_spec):
    story_spec["story"]["scenes"][2]["ui"]["text"] = "Compare <b>these</b> & list them"
    assert spec.validate(story_spec, config, []) == []  # escaped by the engine, so markup is just text
