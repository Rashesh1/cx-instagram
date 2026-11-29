import pytest
from cxig.ig_client import IGClient, IGError

class FakeResp:
    def __init__(self, data, status=200):
        self._d, self.status_code = data, status
    def json(self): return self._d

class FakeSession:
    def __init__(self, script):
        self.script, self.calls = list(script), []
    def _next(self, method, url, **kw):
        self.calls.append((method, url, kw))
        return self.script.pop(0)
    def post(self, url, **kw): return self._next("POST", url, **kw)
    def get(self, url, **kw): return self._next("GET", url, **kw)

def test_publish_carousel_sequence():
    s = FakeSession([
        FakeResp({"id": "c1"}), FakeResp({"id": "c2"}), FakeResp({"id": "c3"}),
        FakeResp({"id": "parent"}),
        FakeResp({"status_code": "FINISHED"}),
        FakeResp({"id": "media123"}),
    ])
    c = IGClient("TOKEN", session=s, sleep=lambda x: None)
    assert c.publish_carousel(["u1", "u2", "u3"], "cap") == "media123"
    assert s.calls[0][2]["data"]["is_carousel_item"] == "true"
    assert s.calls[0][2]["data"]["image_url"] == "u1"
    parent = s.calls[3][2]["data"]
    assert parent["media_type"] == "CAROUSEL" and parent["children"] == "c1,c2,c3" and parent["caption"] == "cap"
    assert s.calls[5][2]["data"]["creation_id"] == "parent"

def test_error_response_raises():
    s = FakeSession([FakeResp({"error": {"message": "bad token", "code": 190}}, 400)])
    c = IGClient("TOKEN", session=s, sleep=lambda x: None)
    with pytest.raises(IGError, match="bad token"):
        c.publish_carousel(["u1", "u2"], "cap")

def test_poll_waits_until_finished():
    s = FakeSession([
        FakeResp({"id": "c1"}), FakeResp({"id": "c2"}), FakeResp({"id": "p"}),
        FakeResp({"status_code": "IN_PROGRESS"}), FakeResp({"status_code": "FINISHED"}),
        FakeResp({"id": "m"}),
    ])
    c = IGClient("T", session=s, sleep=lambda x: None)
    assert c.publish_carousel(["a", "b"], "x") == "m"

def test_poll_error_status_raises():
    s = FakeSession([
        FakeResp({"id": "c1"}), FakeResp({"id": "c2"}), FakeResp({"id": "p"}),
        FakeResp({"status_code": "ERROR"}),
    ])
    c = IGClient("T", session=s, sleep=lambda x: None)
    with pytest.raises(IGError, match="ERROR"):
        c.publish_carousel(["a", "b"], "x")

def test_refresh_token_returns_new():
    s = FakeSession([FakeResp({"access_token": "NEW", "expires_in": 5184000})])
    assert IGClient("OLD", session=s).refresh_token() == "NEW"
    assert s.calls[0][2]["params"]["grant_type"] == "ig_refresh_token"
