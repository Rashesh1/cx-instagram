import pytest
from cxig.models import Post, load_post, save_post, load_queue, validate_post

def make(**over):
    base = dict(
        id="2026-12-01-rail-for-tiles", type="carousel", topic="rail for tiles",
        slides=[
            {"kind": "cover", "title": "Tiles ab train se bhi"},
            {"kind": "info", "title": "Kaise?", "bullets": ["Factory se pickup", "Rail container"]},
            {"kind": "cta", "title": "Enquiry karein", "body": "Bio mein WhatsApp link"},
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
    slides = [{"kind": "info", "title": str(i)} for i in range(11)]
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
