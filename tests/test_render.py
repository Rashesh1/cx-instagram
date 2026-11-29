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
        {"kind": "cover", "title": "A <b>&</b> B"},
        {"kind": "info", "title": "x"}, {"kind": "cta", "title": "y"}])
    assert "A &lt;b&gt;&amp;&lt;/b&gt; B" in build_carousel_html(p, TOKENS)

def test_html_counter_and_brand():
    html = build_carousel_html(make(), TOKENS)
    assert "2/3" in html and "CONTAINER EXPRESS" in html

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
        {"kind": "cover", "title": "Short"},
        {"kind": "info", "title": "Too much", "bullets": [f"Bullet number {i} with words" for i in range(14)]},
        {"kind": "cta", "title": "Ok"}])
    assert unsafe_slides(long, TOKENS) == [2]

@pytest.mark.slow
def test_safe_zone_passes_normal_post():
    from cxig.render import unsafe_slides
    assert unsafe_slides(make(), TOKENS) == []
