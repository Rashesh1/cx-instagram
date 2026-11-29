import pytest
from cxig.models import save_post, load_post
from cxig.publish import pick_due, media_urls, publish_due
from tests.test_models import make

def test_pick_due_only_approved_and_due():
    posts = [
        make(id="a", status="draft", publish_date="2026-12-01"),
        make(id="b", status="approved", publish_date="2026-12-05"),
        make(id="c", status="approved", publish_date="2026-12-02"),
        make(id="d", status="published", publish_date="2026-12-01"),
    ]
    assert pick_due(posts, "2026-12-03").id == "c"
    assert pick_due(posts, "2026-12-01") is None

def test_media_urls():
    assert media_urls(make(id="x"), "me/repo") == [
        f"https://raw.githubusercontent.com/me/repo/main/media/x/slide-{i}.jpg" for i in (1, 2, 3)]

class FakeClient:
    def __init__(self, fail=False): self.fail, self.args = fail, None
    def publish_carousel(self, urls, caption):
        if self.fail: raise RuntimeError("boom")
        self.args = (urls, caption)
        return "media999"

def _setup(tmp_path, **over):
    q = tmp_path / "queue"; q.mkdir()
    save_post(make(id="p1", status="approved", publish_date="2026-12-01", **over), q / "p1.json")
    return q

def test_publish_marks_published(tmp_path):
    q = _setup(tmp_path, caption="Hello", hashtags=["#a", "#b"])
    c = FakeClient()
    assert publish_due(q, "2026-12-01", "me/repo", c, url_ok=lambda u: True) == "p1"
    p = load_post(q / "p1.json")
    assert p.status == "published" and p.ig_media_id == "media999"
    assert c.args[1] == "Hello\n\n#a #b"

def test_publish_failure_keeps_approved(tmp_path):
    q = _setup(tmp_path)
    with pytest.raises(RuntimeError):
        publish_due(q, "2026-12-01", "me/repo", FakeClient(fail=True), url_ok=lambda u: True)
    assert load_post(q / "p1.json").status == "approved"

def test_guard_violation_blocks_publish(tmp_path):
    q = _setup(tmp_path, caption="Sirf ₹45 per sq ft")
    c = FakeClient()
    with pytest.raises(ValueError, match="guard"):
        publish_due(q, "2026-12-01", "me/repo", c, url_ok=lambda u: True)
    assert c.args is None
    assert load_post(q / "p1.json").status == "approved"

def test_missing_media_blocks_publish(tmp_path):
    q = _setup(tmp_path)
    with pytest.raises(FileNotFoundError):
        publish_due(q, "2026-12-01", "me/repo", FakeClient(), url_ok=lambda u: False)
    assert load_post(q / "p1.json").status == "approved"

def test_nothing_due_returns_none(tmp_path):
    q = _setup(tmp_path)
    assert publish_due(q, "2026-11-30", "me/repo", FakeClient(), url_ok=lambda u: True) is None
