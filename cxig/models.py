import json
from dataclasses import dataclass, asdict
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
    from cxig.render import KINDS, missing_photos
    bad = sorted({s.get("kind") for s in p.slides} - KINDS) if p.type == "carousel" else []
    if bad:
        errs.append(f"unknown slide kinds {bad}")
    missing = missing_photos(p)
    if missing:
        errs.append(f"photos not found in assets/photos: {missing}")
    return errs


def load_post(path) -> Post:
    return Post(**json.loads(Path(path).read_text(encoding="utf-8")))


def save_post(post: Post, path) -> None:
    Path(path).write_text(
        json.dumps(asdict(post), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def load_queue(directory=QUEUE_DIR) -> list[Post]:
    posts = [load_post(f) for f in Path(directory).glob("*.json")]
    return sorted(posts, key=lambda p: (p.publish_date, p.id))
