from pathlib import Path
import pytest
import cxig.render as render

FIXTURE_PHOTOS = Path(__file__).parent / "fixtures" / "photos"


@pytest.fixture(autouse=True)
def fixture_photos(monkeypatch, tmp_path):
    import cxig.reel as reel
    monkeypatch.setattr(reel, "VOICE_CACHE", tmp_path / "voicecache")  # never touch the real cache
    # The real library is gitignored (Pexels license); tests use tiny committed images.
    monkeypatch.setattr(render, "PHOTO_DIR", FIXTURE_PHOTOS)
    render._photo_index.cache_clear()
    yield
    render._photo_index.cache_clear()
