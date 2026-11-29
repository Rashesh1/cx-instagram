import requests
from pathlib import Path
from cxig.models import load_queue, save_post, validate_post
from cxig.guard import check_post


def pick_due(posts, today):
    due = [p for p in posts if p.status == "approved" and p.publish_date <= today]
    return min(due, key=lambda p: (p.publish_date, p.id)) if due else None


def media_urls(post, repo):
    base = f"https://raw.githubusercontent.com/{repo}/main/media/{post.id}"
    return [f"{base}/slide-{i}.jpg" for i in range(1, len(post.slides) + 1)]


def _url_ok(url):
    return requests.head(url, timeout=30, allow_redirects=True).status_code == 200


def publish_due(queue_dir, today, repo, client, url_ok=_url_ok):
    """Publish the next due approved post. Returns its id, or None if nothing due."""
    post = pick_due(load_queue(queue_dir), today)
    if post is None:
        return None
    path = Path(queue_dir) / f"{post.id}.json"
    problems = validate_post(post) + check_post(post)
    if problems:
        raise ValueError("; ".join(problems))
    urls = media_urls(post, repo)
    missing = [u for u in urls if not url_ok(u)]
    if missing:
        raise FileNotFoundError(f"media not reachable (render + push first): {missing[0]}")
    caption = post.caption
    if post.hashtags:
        caption += "\n\n" + " ".join(post.hashtags)
    post.ig_media_id = client.publish_carousel(urls, caption)
    post.status = "published"
    save_post(post, path)
    return post.id
