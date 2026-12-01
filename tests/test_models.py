import pytest
from cxig.models import Post, load_post, save_post, load_queue, validate_post

def make(**over):
    base = dict(
        id="2026-12-01-rail-for-tiles", type="carousel", topic="rail for tiles",
        slides=[
            {"kind": "cover", "photo": "fix-a", "title": "Tiles ab *train* se bhi"},
            {"kind": "photo", "photo": "fix-b", "title": "Kaise?",
             "callouts": [{"t": "Factory se pickup", "at": [30, 40]}, {"t": "Rail container"}]},
            {"kind": "cta", "title": "Enquiry karein", "chat": ["Order ready hai", "Ho jayega"]},
        ],
        caption="Caption", hashtags=["#morbi"], status="draft",
        publish_date="2026-12-01", ig_media_id=None,
    )
    base.update(over)
    return Post(**base)

def test_roundtrip(tmp_path):
    p = make()
    f = tmp_path / "p.json"
    save_post(p, f)
    assert load_post(f) == p

def test_validate_ok():
    assert validate_post(make()) == []

def test_validate_bad_type_and_status():
    errs = validate_post(make(type="story", status="maybe"))
    assert any("type" in e for e in errs)
    assert any("status" in e for e in errs)

def test_validate_too_few_slides():
    assert any("slides" in e for e in validate_post(make(slides=[{"kind": "cover", "title": "x"}])))

def test_validate_too_many_slides():
    slides = [{"kind": "steps", "title": str(i), "steps": []} for i in range(11)]
    assert any("slides" in e for e in validate_post(make(slides=slides)))

def test_load_queue_sorted(tmp_path):
    for pid, d in [("b", "2026-12-02"), ("a", "2026-12-01")]:
        save_post(make(id=pid, publish_date=d), tmp_path / f"{pid}.json")
    assert [p.id for p in load_queue(tmp_path)] == ["a", "b"]

def test_validate_caption_too_long():
    # Instagram rejects captions over 2200 chars
    assert any("caption" in e for e in validate_post(make(caption="x" * 2201)))

def test_validate_too_many_hashtags():
    # Instagram allows max 30 hashtags per post
    assert any("hashtags" in e for e in validate_post(make(hashtags=[f"#t{i}" for i in range(31)])))


def test_validate_unknown_kind_and_missing_photo():
    errs = validate_post(make(slides=[
        {"kind": "info", "title": "a"},
        {"kind": "cover", "photo": "no-such-photo", "title": "b"},
        {"kind": "cta", "title": "c"}]))
    assert any("unknown slide kinds" in e for e in errs)
    assert any("no-such-photo" in e for e in errs)

def test_validate_ok_for_fixture():
    assert validate_post(make()) == []


def test_validate_photo_twice_in_post():
    errs = validate_post(make(slides=[
        {"kind": "cover", "photo": "fix-a", "title": "a"},
        {"kind": "photo", "photo": "fix-a", "title": "b"},
        {"kind": "cta", "title": "c"}]))
    assert any("used twice" in e for e in errs)

def test_validate_news_needs_sources():
    assert any("source" in e for e in validate_post(make(pillar="news")))
    assert validate_post(make(pillar="news", sources=["https://example.com"])) == []

def test_reuse_conflicts_within_30_days():
    from cxig.models import reuse_conflicts
    a = make(id="a", publish_date="2026-12-01")
    b = make(id="b", publish_date="2026-12-20")
    c = make(id="c", publish_date="2027-02-01")
    out = reuse_conflicts([a, b, c])
    assert out["a"] == ["fix-a", "fix-b"] and "c" not in out


def test_narrator_must_be_an_owner_picked_voice():
    from cxig.models import NARRATORS
    assert validate_post(make()) == [] and make().narrator in NARRATORS
    assert validate_post(make(narrator="Sulafat")) == []
    assert any("narrator" in e for e in validate_post(make(narrator="Bob")))
    assert NARRATORS["Sadaltager"] != NARRATORS["Sulafat"]  # separate free daily quotas
