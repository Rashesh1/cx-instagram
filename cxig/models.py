import json
from dataclasses import dataclass, asdict, field
from datetime import date
from pathlib import Path

VALID_TYPES = {"carousel", "reel"}
VALID_STATUS = {"draft", "approved", "published"}
QUEUE_DIR = Path("content/queue")


@dataclass
class Post:
    id: str
    type: str
    topic: str
    slides: list
    caption: str
    hashtags: list
    status: str
    publish_date: str  # YYYY-MM-DD
    ig_media_id: str | None = None
    pillar: str = "service"  # service = how our rail service works; news = trade news for dealers
    sources: list = field(default_factory=list)  # news only: links the facts came from
    narrator: str = "Sadaltager"  # reel voice, a key of NARRATORS


PILLARS = {"service", "news"}
# owner-picked Gemini voices (male, female). Each runs on its own model, so each has its own
# free daily quota (10 voiced lines/day per model).
NARRATORS = {"Sadaltager": "gemini-3.8-flash-tts", "Sulafat": "gemini-3.8-flash-lite-tts"}
REUSE_DAYS = 30
MAX_AI_PHOTOS = 1  # website images are mostly AI-generated; real photos first


def validate_post(p: Post) -> list[str]:
    errs = []
    if p.type not in VALID_TYPES:
        errs.append(f"type must be one of {sorted(VALID_TYPES)}, got {p.type!r}")
    if p.status not in VALID_STATUS:
        errs.append(f"status must be one of {sorted(VALID_STATUS)}, got {p.status!r}")
    if p.type == "carousel" and not (3 <= len(p.slides) <= 10):
        errs.append(f"slides must be 3-10 for a carousel, got {len(p.slides)}")
    if len(p.caption) > 2200:  # Instagram API hard limit
        errs.append(f"caption must be <= 2200 chars, got {len(p.caption)}")
    if len(p.hashtags) > 30:  # Instagram API hard limit
        errs.append(f"hashtags must be <= 30, got {len(p.hashtags)}")
    from cxig.render import KINDS, missing_photos, photo_names
    bad = sorted({s.get("kind") for s in p.slides} - KINDS) if p.type == "carousel" else []
    if bad:
        errs.append(f"unknown slide kinds {bad}")
    missing = missing_photos(p)
    if missing:
        errs.append(f"photos not found in assets/photos: {missing}")
    if p.pillar not in PILLARS:
        errs.append(f"pillar must be one of {sorted(PILLARS)}, got {p.pillar!r}")
    if p.narrator not in NARRATORS:
        errs.append(f"narrator must be one of {sorted(NARRATORS)}, got {p.narrator!r}")
    if p.pillar == "news" and not p.sources:
        errs.append("news posts need at least one source link")
    used = [n for s in p.slides for n in photo_names(s)]
    dupes = sorted({n for n in used if used.count(n) > 1})
    if dupes:
        errs.append(f"photo used twice in one post: {dupes}")
    ai = sorted({n for n in used if n in _ai_photos()})
    if len(ai) > MAX_AI_PHOTOS:
        errs.append(f"max {MAX_AI_PHOTOS} AI-generated photo per post, got {ai}")
    return errs


def _ai_photos() -> set:
    lib = Path("assets/library.json")
    if not lib.exists():
        return set()
    return {x["id"] for x in json.loads(lib.read_text()) if x["ai"]}


def reuse_conflicts(posts, days=REUSE_DAYS) -> dict:
    """post id -> photos another post already used within `days` days (feed shouldn't repeat)."""
    from cxig.render import photo_names
    out = {}
    for p in posts:
        mine = {n for s in p.slides for n in photo_names(s)}
        d = date.fromisoformat(p.publish_date)
        clash = {n for q in posts if q.id != p.id and abs((date.fromisoformat(q.publish_date) - d).days) < days
                 for s in q.slides for n in photo_names(s)} & mine
        if clash:
            out[p.id] = sorted(clash)
    return out


def load_post(path) -> Post:
    return Post(**json.loads(Path(path).read_text(encoding="utf-8")))


def save_post(post: Post, path) -> None:
    Path(path).write_text(
        json.dumps(asdict(post), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def load_queue(directory=QUEUE_DIR) -> list[Post]:
    posts = [load_post(f) for f in Path(directory).glob("*.json")]
    return sorted(posts, key=lambda p: (p.publish_date, p.id))
