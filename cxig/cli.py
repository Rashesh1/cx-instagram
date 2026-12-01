import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

from cxig.models import load_queue, validate_post, reuse_conflicts, QUEUE_DIR, NARRATORS
from cxig.guard import check_post

TOKENS = Path("brand/tokens.json")


def _problems(p, clashes):
    probs = validate_post(p) + check_post(p)
    if p.id in clashes:
        probs.append(f"photos repeat another post within 30 days: {clashes[p.id]}")
    return probs


def cmd_validate(_a):
    bad = 0
    posts = load_queue(QUEUE_DIR)
    clashes = reuse_conflicts(posts)
    for p in posts:
        probs = _problems(p, clashes)
        print(("FAIL " if probs else "ok   ") + p.id + (": " + "; ".join(probs) if probs else ""))
        bad += bool(probs)
    return 1 if bad else 0


def cmd_render(a):
    from cxig.render import render_jpg, unsafe_slides
    tokens = json.loads(TOKENS.read_text(encoding="utf-8"))
    posts = load_queue(QUEUE_DIR)
    clashes = reuse_conflicts(posts)
    for p in posts:
        if a.id not in ("all", p.id):
            continue
        probs = _problems(p, clashes)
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


def cmd_reel(a):
    from cxig.reel import render_reel, gemini_key, gemini_synth, default_synth
    tokens = json.loads(TOKENS.read_text(encoding="utf-8"))
    posts = load_queue(QUEUE_DIR)
    clashes = reuse_conflicts(posts)
    for p in posts:
        if a.id not in ("all", p.id):
            continue
        probs = _problems(p, clashes)
        if probs:
            print(f"skip {p.id}: {'; '.join(probs)}")
            continue
        if not any(s.get("say") or s.get("voice") for s in p.slides):
            print(f"skip {p.id}: no voiceover lines (`voice`) yet")
            continue
        who = a.voice or p.narrator
        synth = gemini_synth(voice=who, model=NARRATORS[who]) if gemini_key() else default_synth()
        out = render_reel(p, tokens, Path("media") / p.id / "reel.mp4", music=a.music, synth=synth)
        print(f"reel {out}")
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
    pid = publish_due(QUEUE_DIR, today, repo, IGClient(os.environ["IG_TOKEN"], os.environ["IG_USER_ID"]))
    print("published" if pid else "nothing due", pid or "")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="cxig")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate").set_defaults(fn=cmd_validate)
    r = sub.add_parser("render"); r.add_argument("id", nargs="?", default="all"); r.set_defaults(fn=cmd_render)
    rl = sub.add_parser("reel"); rl.add_argument("id", nargs="?", default="all")
    rl.add_argument("--voice", choices=sorted(NARRATORS), help="override the post's narrator"); rl.add_argument("--music"); rl.set_defaults(fn=cmd_reel)
    pb = sub.add_parser("publish")
    pb.add_argument("--dry-run", action="store_true"); pb.add_argument("--today")
    pb.set_defaults(fn=cmd_publish)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
