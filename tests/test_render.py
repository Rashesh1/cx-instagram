import json
import pytest
from pathlib import Path
from cxig.render import build_carousel_html, render_jpg
from tests.test_models import make

TOKENS = json.loads(Path("brand/tokens.json").read_text(encoding="utf-8"))

def test_html_has_one_slide_per_slide():
    assert build_carousel_html(make(), TOKENS).count('class="slide ') == 3

def test_html_escapes_text():
    p = make(slides=[
        {"kind": "cover", "photo": "fix-a", "title": "A <b>&</b> *B*"},
        {"kind": "steps", "title": "x", "steps": [{"t": "<i>"}]}, {"kind": "cta", "title": "y"}])
    html = build_carousel_html(p, TOKENS)
    assert "A &lt;b&gt;&amp;&lt;/b&gt; <em>B</em>" in html and "&lt;i&gt;" in html

def test_html_counter_and_brand():
    html = build_carousel_html(make(), TOKENS)
    assert "02/03" in html and TOKENS["brand_name"] in html

def test_cta_line_in_cta_slide():
    assert TOKENS["cta_line"] in build_carousel_html(make(), TOKENS)

@pytest.mark.slow
def test_jpg_valid(tmp_path):
    render_jpg(make(), TOKENS, tmp_path)
    files = sorted(tmp_path.glob("slide-*.jpg"))
    assert len(files) == 3
    assert files[0].read_bytes()[:2] == b"\xff\xd8"  # JPEG magic bytes; Instagram rejects PNG

@pytest.mark.slow
def test_safe_zone_flags_overflowing_slide():
    from cxig.render import unsafe_slides
    long = make(slides=[
        {"kind": "cover", "photo": "fix-a", "title": "Short"},
        {"kind": "steps", "title": "Too much", "steps": [{"t": f"Step number {i} with words", "d": "more"} for i in range(14)]},
        {"kind": "cta", "title": "Ok"}])
    assert unsafe_slides(long, TOKENS) == [2]

@pytest.mark.slow
def test_safe_zone_passes_normal_post():
    from cxig.render import unsafe_slides
    assert unsafe_slides(make(), TOKENS) == []


def test_rich_markup():
    from cxig.render import rich
    assert rich("a *b* ==c==\nd") == "a <em>b</em> <mark>c</mark><br>d"


def test_news_pillar_gets_dark_theme_and_tag():
    html = build_carousel_html(make(pillar="news", sources=["x"]), TOKENS)
    assert html.count('class="slide news ') == 3 and TOKENS["news_tag"] in html


@pytest.mark.slow
def test_render_removes_stale_slides(tmp_path):
    (tmp_path / "slide-9.jpg").write_bytes(b"old")
    render_jpg(make(), TOKENS, tmp_path)
    assert sorted(p.name for p in tmp_path.glob("slide-*.jpg")) == ["slide-1.jpg", "slide-2.jpg", "slide-3.jpg"]


def test_timeline_and_checklist_render_and_cta_action():
    p = make(slides=[
        {"kind": "timeline", "title": "T", "stops": [{"when": "March", "t": "a", "d": "b"}, {"when": "Now", "t": "c", "now": True}]},
        {"kind": "checklist", "photo": "fix-a", "title": "C", "items": ["x", "y"], "verdict": "3 *haan*"},
        {"kind": "cta", "title": "Bye", "action": "Follow karein"}])
    html = build_carousel_html(p, TOKENS)
    assert 'class="stop now"' in html and "<li>x</li>" in html and "Follow karein →" in html
