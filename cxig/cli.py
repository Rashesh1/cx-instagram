import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

from cxig.models import load_queue, validate_post, QUEUE_DIR
from cxig.guard import check_post

TOKENS = Path("brand/tokens.json")


def cmd_validate(_a):
    bad = 0
    for p in load_queue(QUEUE_DIR):
        probs = validate_post(p) + check_post(p)
        print(("FAIL " if probs else "ok   ") + p.id + (": " + "; ".join(probs) if probs else ""))
        bad += bool(probs)
    return 1 if bad else 0


def cmd_render(a):
    from cxig.render import render_jpg, unsafe_slides
    tokens = json.loads(TOKENS.read_text(encoding="utf-8"))
    for p in load_queue(QUEUE_DIR):
        if a.id not in ("all", p.id):
            continue
        probs = validate_post(p) + check_post(p)
        if probs:
            print(f"skip {p.id}: {'; '.join(probs)}")
            continue
        bad = unsafe_slides(p, tokens)
        if bad:
            print(f"skip {p.id}: text outside safe zone on slides {bad}, shorten them")
            continue
        render_jpg(p, tokens, Path("media") / p.id)
        print(f"rendered {p.id}")
    return 0


def cmd_publish(a):
    from cxig.ig_client import IGClient
    from cxig.publish import publish_due, pick_due, media_urls
    today = a.today or date.today().isoformat()
    repo = os.environ["GITHUB_REPOSITORY"]
    if a.dry_run:
        p = pick_due(load_queue(QUEUE_DIR), today)
        print("dry-run:", p.id if p else "nothing due")
        if p:
            print("\n".join(media_urls(p, repo)))
        return 0
    pid = publish_due(QUEUE_DIR, today, repo, IGClient(os.environ["IG_TOKEN"]))
    print("published" if pid else "nothing due", pid or "")
    return 0


def cmd_refresh(_a):
    from cxig.ig_client import IGClient
    print(IGClient(os.environ["IG_TOKEN"]).refresh_token())
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="cxig")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate").set_defaults(fn=cmd_validate)
    r = sub.add_parser("render"); r.add_argument("id", nargs="?", default="all"); r.set_defaults(fn=cmd_render)
    pb = sub.add_parser("publish")
    pb.add_argument("--dry-run", action="store_true"); pb.add_argument("--today")
    pb.set_defaults(fn=cmd_publish)
    sub.add_parser("refresh").set_defaults(fn=cmd_refresh)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
