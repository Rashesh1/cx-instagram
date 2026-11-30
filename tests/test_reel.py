import json
from pathlib import Path
from cxig.reel import build_reel_html, _points, _photo
from tests.test_models import make

TOKENS = json.loads(Path("brand/tokens.json").read_text(encoding="utf-8"))


def test_points_per_kind():
    assert _points({"kind": "steps", "steps": [{"t": "a"}, {"t": "b"}]}) == ["a", "b"]
    assert _points({"kind": "timeline", "stops": [{"when": "March", "t": "x"}]}) == ["March: x"]
    assert _points({"kind": "compare", "cols": [{"items": ["no"]}, {"items": ["yes"], "hi": True}]}) == ["yes"]
    assert _points({"kind": "stat", "number": "90+", "unit": "containers"}) == ["90+ containers"]


def test_photo_falls_back_to_nested_then_previous():
    assert _photo({"kind": "steps", "steps": [{"t": "a", "photo": "fix-b"}]}, "fix-a") == "fix-b"
    assert _photo({"kind": "cta"}, "fix-a") == "fix-a"


def test_reel_html_has_scene_per_voiced_slide_and_escapes():
    scenes = [{"start": 0, "dur": 2.0, "photo": "fix-a", "title": "Rail *sahi* hai", "label": "01",
               "points": ["<b>x</b>"], "cap": "Rail sahi"},
              {"start": 2.0, "dur": 1.5, "photo": "fix-b", "title": "Bye", "label": "", "points": [], "cap": "Bye"}]
    html = build_reel_html(make(), TOKENS, scenes)
    assert html.count('class="scene"') == 2 and "<em>sahi</em>" in html and "&lt;b&gt;x&lt;/b&gt;" in html
    assert "setT" in html and '"dur": 1.5' in html
