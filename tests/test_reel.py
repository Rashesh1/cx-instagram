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
               "points": ["<b>x</b>"], "point_at": [0.5], "lines": [{"start": 0, "dur": 1.4, "cap": "Rail sahi"}]},
              {"start": 2.0, "dur": 1.5, "photo": "fix-b", "title": "Bye", "label": "", "points": [], "point_at": None,
               "lines": [{"start": 0, "dur": 0.9, "cap": "Bye"}]}]
    html = build_reel_html(make(), TOKENS, scenes)
    assert html.count('class="scene"') == 2 and "<em>sahi</em>" in html and "&lt;b&gt;x&lt;/b&gt;" in html
    assert "setT" in html and '"dur": 1.5' in html and "<p><span>Rail</span> <span>sahi</span></p>" in html


def test_lines_drive_caption_and_points_timing():
    from cxig.reel import plan_scenes
    from tests.test_models import make
    durs = iter([1.0, 2.0, 1.5])
    post = make(slides=[
        {"kind": "checklist", "photo": "fix-a", "title": "T", "items": ["q1", "q2"],
         "voice": [{"say": "intro", "cap": "Intro line"},
                   {"say": "one", "cap": "Question one", "show": 1},
                   {"say": "two", "cap": "Question two", "show": 2}]},
        {"kind": "cta", "title": "x"}, {"kind": "cta", "title": "y"}])
    scenes = plan_scenes(post, "/tmp", synth=lambda text, out: next(durs))
    sc = scenes[0]
    g = 0.12  # LINE_GAP after every line
    assert [round(l["start"], 2) for l in sc["lines"]] == [0.0, 1.0 + g, 3.0 + 2 * g]
    assert [l["cap"] for l in sc["lines"]] == ["Intro line", "Question one", "Question two"]
    assert [round(x, 2) for x in sc["point_at"]] == [1.0 + g, 3.0 + 2 * g]  # point appears when its line starts
    assert abs(sc["dur"] - (4.5 + 3 * g + 0.6)) < 1e-9


def test_plain_say_string_still_works():
    from cxig.reel import plan_scenes
    from tests.test_models import make
    post = make(slides=[{"kind": "cover", "photo": "fix-a", "title": "T", "say": "hello", "cap": "Hello"},
                        {"kind": "cta", "title": "x"}, {"kind": "cta", "title": "y"}])
    sc = plan_scenes(post, "/tmp", synth=lambda text, out: 2.0)[0]
    assert sc["lines"] == [{"start": 0.0, "dur": 2.12, "cap": "Hello", "audio": sc["lines"][0]["audio"]}]


def test_gemini_synth_parses_audio_and_retries(tmp_path, monkeypatch):
    import base64, io, wave
    from cxig import reel
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(reel, "trim_silence", lambda p: 1.25)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(b"\0\0" * 2400)
    ok = {"steps": [{"type": "model_output", "content": [{"type": "audio", "data": base64.b64encode(buf.getvalue()).decode()}]}]}

    class R:
        def __init__(s, code, js): s.status_code, s._js, s.text = code, js, ""
        def json(s): return s._js
    calls = []

    class S:
        def post(s, url, json, timeout, headers):
            calls.append((url, json, headers))
            return R(429, {}) if len(calls) == 1 else R(200, ok)
    synth = reel.gemini_synth(voice="Achird", session=S(), sleep=lambda s: None)
    assert synth("नमस्ते", tmp_path / "a.wav") == 1.25
    assert (tmp_path / "a.wav").read_bytes()[:4] == b"RIFF" and len(calls) == 2
    body = calls[1][1]
    assert body["generation_config"]["speech_config"][0]["voice"] == "Achird"
    assert body["input"][0]["content"][0]["annotations"][0]["type"] == "speech_metadata"
    assert calls[1][2]["x-goog-api-key"] == "k"


def _fake_gemini(monkeypatch):
    """Fake Gemini HTTP session that always returns a tiny wav; records request bodies."""
    import base64, io, wave
    from cxig import reel
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.setattr(reel, "trim_silence", lambda p: 1.25)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(b"\0\0" * 2400)
    ok = {"steps": [{"content": [{"type": "audio", "data": base64.b64encode(buf.getvalue()).decode()}]}]}

    class R:
        status_code, text = 200, ""
        def json(s): return ok
    calls = []

    class S:
        def post(s, url, json, timeout, headers): calls.append(json); return R()
    return S(), calls


def test_gemini_cache_makes_rerenders_free(tmp_path, monkeypatch):
    from cxig import reel
    monkeypatch.setattr(reel, "_duration", lambda p: 1.25)
    sess, calls = _fake_gemini(monkeypatch)
    synth = reel.gemini_synth(voice="Achird", session=sess, cache_dir=tmp_path / "cache")
    synth("नमस्ते", tmp_path / "a.wav")
    assert synth("नमस्ते", tmp_path / "b.wav") == 1.25
    assert len(calls) == 1 and (tmp_path / "b.wav").read_bytes()[:4] == b"RIFF"
    reel.gemini_synth(voice="Charon", session=sess, cache_dir=tmp_path / "cache")("नमस्ते", tmp_path / "c.wav")
    assert len(calls) == 2  # other voice = other cache entry


def test_gemini_daily_limit_fails_fast(tmp_path, monkeypatch):
    import pytest
    from cxig import reel

    class R:
        status_code = 429
        text = '{"error":{"message":"Rate limit exceeded (limit: 10 requests per day on Free Tier). Please retry in 22h43m46s"}}'
    calls, sleeps = [], []

    class S:
        def post(s, *a, **k): calls.append(1); return R()
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    synth = reel.gemini_synth(session=S(), sleep=sleeps.append, cache_dir=tmp_path)
    with pytest.raises(RuntimeError, match="22h43m"):
        synth("नमस्ते", tmp_path / "a.wav")
    assert len(calls) == 1 and sleeps == []


def test_headline_markup_spanning_words_is_kept():
    from cxig.reel import _words_html
    html = _words_html("Tiles ke saath\n*aur kya* aa sakta hai? ==ek plan==")
    assert "*" not in html and "==" not in html
    assert "<em>aur kya</em>" in html and "<mark>ek plan</mark>" in html


def test_five_stop_timeline_shows_all_five_points():
    from cxig.reel import plan_scenes, build_reel_html
    from tests.test_models import make
    post = make(slides=[{"kind": "timeline", "photo": "fix-a", "title": "T",
                         "stops": [{"when": f"W{k}", "t": f"e{k}"} for k in range(5)],
                         "voice": [{"say": "a", "cap": "A", "show": 2}, {"say": "b", "cap": "B", "show": 5}]},
                        {"kind": "cta", "title": "x"}])
    sc = plan_scenes(post, "/tmp", synth=lambda text, out: 1.0)[0]
    assert len(sc["points"]) == 5 and len(sc["point_at"]) == 5
    html = build_reel_html(post, {"night": "#000", "paper": "#111", "ink": "#222", "signal": "#333", "teal": "#444",
                                  "white": "#555", "brand_name": "CX"}, [sc])
    assert "window.fit" in html and "visibility = u < 0" in html
