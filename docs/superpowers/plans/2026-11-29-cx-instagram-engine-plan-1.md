# CX Instagram Engine — Plan 1: Carousel Pipeline + Daily Publisher

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A free pipeline where approved carousel posts (JSON in git) are rendered to PNG, and a GitHub Actions cron publishes one per day to Instagram via the official Graph API, with automatic token refresh.

**Architecture:** Python package `cxig`. Posts live as JSON files in `content/queue/`. Rendering is done locally (`python -m cxig render`) and the PNGs are committed under `media/<id>/`, so the daily Action needs no browser: it only reads the queue, builds `raw.githubusercontent.com` URLs, calls the Graph API, flips status to `published`, and commits. A guard module blocks rates, fixed delivery dates and guarantee claims before a post can be rendered or published.

**Tech Stack:** Python 3.11+, requests, Playwright (Chromium, local render only), pytest, GitHub Actions, Instagram API with Instagram Login (`graph.instagram.com`).

**Out of scope (later plans):** Plan 2 = reels (edge-tts Hinglish + ffmpeg). Plan 3 = WhatsApp approval via Kapso + failure alerts. Plan 4 = intel-fed autonomous writer with free-LLM router + autonomy ramp. In Plan 1, "approval" = you change `"status": "draft"` to `"approved"` in the JSON (or tell Claude to).

**Working directory for all tasks:** `/Users/rasheshdalmia/Business/ContainerXpress/instagram`

---

## File Structure

```
instagram/
  requirements.txt            pinned deps
  pytest.ini                  test config
  .gitignore
  cxig/__init__.py            empty
  cxig/models.py              Post dataclass, load/save/validate, queue listing
  cxig/guard.py               rule checker -> list of problems
  cxig/render.py              post -> HTML -> PNG slides
  cxig/ig_client.py           Graph API calls (carousel, refresh)
  cxig/publish.py             pick due post, publish, mark status
  cxig/cli.py                 argparse entry: validate | render | publish | refresh
  cxig/__main__.py            python -m cxig
  brand/tokens.json           colours, fonts, brand strings
  brand/TASTE.md              voice + banned claims + lessons log
  content/queue/*.json        one post per file
  media/<id>/slide-N.png      rendered slides (committed)
  tests/test_models.py  tests/test_guard.py  tests/test_render.py
  tests/test_ig_client.py  tests/test_publish.py
  .github/workflows/publish.yml   daily cron
  .github/workflows/refresh-token.yml   weekly cron
```

---

### Task 1: Scaffold, deps, GitHub repo

**Files:**
- Create: `requirements.txt`, `pytest.ini`, `.gitignore`, `cxig/__init__.py`, `cxig/__main__.py`

- [ ] **Step 1: Create files**

`requirements.txt`:
```
requests==2.32.3
playwright==1.48.0
pytest==8.3.3
```
`pytest.ini`:
```
[pytest]
testpaths = tests
markers =
    slow: needs Chromium via Playwright
```
`.gitignore`:
```
.venv/
__pycache__/
.pytest_cache/
.env
*.pyc
```
`cxig/__init__.py`: empty file.
`cxig/__main__.py`:
```python
from cxig.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 2: Install**

Run:
```bash
cd /Users/rasheshdalmia/Business/ContainerXpress/instagram
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && playwright install chromium
```
Expected: installs finish with no error; `pytest --version` prints `pytest 8.3.3`.

- [ ] **Step 3: Create the public GitHub repo** (public is required so Meta can fetch `raw.githubusercontent.com` images; it contains only public marketing content, secrets live in GitHub Secrets)

Run:
```bash
gh repo create cx-instagram --public --source . --remote origin
```
Expected: prints repo URL under account `Rashesh1`.

- [ ] **Step 4: Commit and push**

```bash
git add -A
git commit -m "chore: scaffold cxig package and deps

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
git branch -M main && git push -u origin main
```

---

### Task 2: Post model and queue loader

**Files:**
- Create: `cxig/models.py`
- Test: `tests/test_models.py`

- [ ] **Step 1: Write failing tests** (`tests/test_models.py`)

```python
import json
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

def test_validate_bad_type_status_slides():
    errs = validate_post(make(type="story", status="maybe", slides=[{"kind": "cover", "title": "x"}]))
    assert any("type" in e for e in errs)
    assert any("status" in e for e in errs)
    assert any("slides" in e for e in errs)

def test_validate_too_many_slides():
    slides = [{"kind": "info", "title": str(i)} for i in range(11)]
    assert any("slides" in e for e in validate_post(make(slides=slides)))

def test_load_queue_sorted(tmp_path):
    for pid, d in [("b", "2026-12-02"), ("a", "2026-12-01")]:
        save_post(make(id=pid, publish_date=d), tmp_path / f"{pid}.json")
    assert [p.id for p in load_queue(tmp_path)] == ["a", "b"]
```

- [ ] **Step 2: Run, expect FAIL**

Run: `pytest tests/test_models.py -v`
Expected: FAIL `ModuleNotFoundError: cxig.models`

- [ ] **Step 3: Implement** (`cxig/models.py`)

```python
import json
from dataclasses import dataclass, asdict
from pathlib import Path

VALID_TYPES = {"carousel", "reel"}
VALID_STATUS = {"draft", "approved", "published", "failed"}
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
```

- [ ] **Step 4: Run, expect PASS**

Run: `pytest tests/test_models.py -v` → 5 passed.

- [ ] **Step 5: Commit**

```bash
git add cxig/models.py tests/test_models.py
git commit -m "feat: post model, validation, queue loader

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 3: Guard (business-rule checker)

Rules come from the business rules: never quote rates, never promise fixed delivery dates, no absolute guarantees.

**Files:**
- Create: `cxig/guard.py`
- Test: `tests/test_guard.py`

- [ ] **Step 1: Write failing tests** (`tests/test_guard.py`)

```python
from cxig.guard import check_post, post_text
from tests.test_models import make

def problems(**over):
    return check_post(make(**over))

def test_clean_post_passes():
    assert problems() == []

def test_rate_rupee_symbol_blocked():
    assert problems(caption="Sirf ₹45 per sq ft")

def test_rate_per_tonne_blocked():
    assert problems(caption="Rate 1800 per tonne only")

def test_rs_number_blocked():
    assert problems(slides=[
        {"kind": "cover", "title": "Rs. 5000 mein"},
        {"kind": "info", "title": "a"}, {"kind": "cta", "title": "b"}])

def test_fixed_delivery_date_blocked():
    assert problems(caption="Maal 12 December ko deliver hoga")
    assert problems(caption="Your goods will arrive on 15th Jan")

def test_guarantee_blocked():
    assert problems(caption="100% safe, no damage guarantee")

def test_delivery_window_allowed():
    assert problems(caption="Delivery window 12-16 din ka hota hai") == []

def test_post_text_collects_everything():
    t = post_text(make())
    assert "Tiles ab train se bhi" in t and "Factory se pickup" in t and "Caption" in t
```
Note: `tests/__init__.py` must exist so `from tests.test_models import make` works — create an empty `tests/__init__.py` in this step.

- [ ] **Step 2: Run, expect FAIL** (`ModuleNotFoundError: cxig.guard`)

Run: `pytest tests/test_guard.py -v`

- [ ] **Step 3: Implement** (`cxig/guard.py`)

```python
import re

MONTHS = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*"

RULES = [
    ("rate/price quoted", re.compile(r"₹|\brs\.?\s*\d|\binr\s*\d|\d\s*(/|per)\s*(tonne|ton|mt|kg|sq\.?\s?ft|box)\b", re.I)),
    ("fixed delivery date", re.compile(
        rf"(\bon\s+|\bby\s+|\bko\s+)?\d{{1,2}}(st|nd|rd|th)?\s+{MONTHS}\b.*\b(deliver|arrive|pahunch|milega|hoga)|"
        rf"\b(deliver|arrive|pahunch|milega)\w*.*\b\d{{1,2}}(st|nd|rd|th)?\s+{MONTHS}\b", re.I)),
    ("absolute guarantee", re.compile(r"\bguarantee|100\s*%|no damage|zero damage|cheapest|sabse sasta", re.I)),
]


def post_text(post) -> str:
    parts = [post.caption]
    for s in post.slides:
        parts += [s.get("title", ""), s.get("body", "")]
        parts += s.get("bullets", [])
    return "\n".join(p for p in parts if p)


def check_post(post) -> list[str]:
    text = post_text(post)
    return [f"guard: {name}" for name, rx in RULES if rx.search(text)]
```

- [ ] **Step 4: Run, expect PASS** — `pytest tests/test_guard.py -v` → 8 passed. If the fixed-date regex over/under-matches, fix the regex, not the tests (the tests encode the business rule).

- [ ] **Step 5: Commit**

```bash
git add cxig/guard.py tests/__init__.py tests/test_guard.py
git commit -m "feat: guard blocks rates, fixed dates, guarantees

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 4: Brand tokens and TASTE.md

**Files:**
- Create: `brand/tokens.json`, `brand/TASTE.md`

- [ ] **Step 1: Write `brand/tokens.json`**

```json
{
  "brand_name": "CONTAINER EXPRESS",
  "navy": "#1B2F5B",
  "teal": "#4BADA0",
  "cream": "#F7F4EF",
  "ink": "#0C0C0C",
  "font_heading": "Plus Jakarta Sans",
  "font_body": "Inter",
  "cta_line": "Enquiry ke liye bio mein WhatsApp link"
}
```

- [ ] **Step 2: Write `brand/TASTE.md`**

```markdown
# Container Express — Instagram Taste Profile

Every generation (human or model) must read this first. Update the Lessons log after every rejection or edit.

## Audience
Tile/marble dealers and distributors in Siliguri, Patna, Guwahati, Dhamalgao/Dibrugarh; Morbi factory owners who recommend freight partners. Mid-range Android, short attention.

## Voice
Hinglish in Roman script. Dealer-to-dealer, calm, practical. Short sentences. No hype, no emoji in titles, no "we are committed to excellence" filler. Explain, do not boast.

## Core message ladder (rotate)
1. Tiles ab railway se bhi aa sakte hain (many dealers do not know this).
2. Tiles ke upar halka maal bhi ja sakta hai: sanitaryware, cartons, disposable cutlery, other light goods (subject to enquiry).
3. Door-to-door: factory pickup in Morbi to your city, GST invoice, documents handled.
4. Updates without asking: status update every 3-4 days, delay told first.
5. Honest rail vs truck: rail is for bulk and planning, not for everyone.

## Hard bans (guard enforces most)
- No rates or prices. Ever.
- No fixed delivery dates. Use windows ("kuch hafton ka window"), no specific day counts unless confirmed by owner.
- No "guarantee", "100%", "cheapest", "no damage".
- No competitor names. No Prestine mention.
- No claims we cannot back (certifications, numbers of clients, ratings).

## Visual
Navy #1B2F5B, teal #4BADA0, cream #F7F4EF. Plus Jakarta Sans headings, Inter body. Cover = navy, info = cream, last slide = CTA navy. No stock handshake photos.

## Reference posts
(Add links/screenshots the owner likes here.)

## Lessons log
(Date: what was rejected/edited and why.)
```

- [ ] **Step 3: Commit**

```bash
git add brand
git commit -m "docs: brand tokens and taste profile

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 5: Carousel renderer

**Files:**
- Create: `cxig/render.py`
- Test: `tests/test_render.py`

- [ ] **Step 1: Write failing tests** (`tests/test_render.py`)

```python
import json
import struct
import pytest
from pathlib import Path
from cxig.render import build_carousel_html, render_png
from tests.test_models import make

TOKENS = json.loads(Path("brand/tokens.json").read_text(encoding="utf-8"))

def test_html_has_one_slide_per_slide():
    html = build_carousel_html(make(), TOKENS)
    assert html.count('class="slide ') == 3

def test_html_escapes_text():
    p = make(slides=[
        {"kind": "cover", "title": "A <b>&</b> B"},
        {"kind": "info", "title": "x"}, {"kind": "cta", "title": "y"}])
    html = build_carousel_html(p, TOKENS)
    assert "A &lt;b&gt;&amp;&lt;/b&gt; B" in html

def test_html_counter_and_brand():
    html = build_carousel_html(make(), TOKENS)
    assert "2/3" in html and "CONTAINER EXPRESS" in html

def test_cta_line_in_cta_slide():
    assert TOKENS["cta_line"] in build_carousel_html(make(), TOKENS)

@pytest.mark.slow
def test_png_size(tmp_path):
    render_png(make(), TOKENS, tmp_path)
    files = sorted(tmp_path.glob("slide-*.png"))
    assert len(files) == 3
    w, h = struct.unpack(">II", files[0].read_bytes()[16:24])
    assert (w, h) == (1080, 1350)
```

- [ ] **Step 2: Run, expect FAIL** — `pytest tests/test_render.py -v` (`ModuleNotFoundError: cxig.render`)

- [ ] **Step 3: Implement** (`cxig/render.py`)

```python
from html import escape
from pathlib import Path

CSS = """
*{box-sizing:border-box;margin:0}
body{background:#888}
.slide{width:1080px;height:1350px;position:relative;overflow:hidden;
  font-family:'{body}',system-ui,sans-serif;padding:96px 88px;display:flex;flex-direction:column}
h1,h2{font-family:'{head}',system-ui,sans-serif;font-weight:800;letter-spacing:-0.02em}
.cover,.cta{background:{navy};color:{cream};justify-content:flex-end}
.cover h1,.cta h2{font-size:92px;line-height:1.04}
.cover .brand,.info .brand{position:absolute;top:80px;left:88px;font-weight:700;letter-spacing:.18em;font-size:26px;color:{teal}}
.cover .swipe{margin-top:56px;font-size:30px;color:{teal};font-weight:600}
.rule{width:120px;height:6px;background:{teal};margin-bottom:48px}
.info{background:{cream};color:{navy};justify-content:center}
.info h2{font-size:72px;line-height:1.08;margin-bottom:56px}
.info ul{list-style:none;padding:0}
.info li{font-size:44px;line-height:1.3;padding:22px 0 22px 56px;position:relative;color:{ink}}
.info li::before{content:"";position:absolute;left:0;top:44px;width:24px;height:24px;border-radius:50%;background:{teal}}
.info p.body{font-size:44px;line-height:1.4;color:{ink}}
.counter{position:absolute;bottom:64px;right:88px;font-size:26px;opacity:.55}
.cta p{font-size:44px;line-height:1.4;margin-top:36px;color:{cream}}
.cta .line{margin-top:56px;font-size:36px;color:{teal};font-weight:700}
"""


def _css(t):
    out = CSS
    for key, val in {"head": t["font_heading"], "body": t["font_body"], "navy": t["navy"],
                     "teal": t["teal"], "cream": t["cream"], "ink": t["ink"]}.items():
        out = out.replace("{" + key + "}", val)
    return out


def _slide(s, i, n, t):
    e = escape
    kind = s["kind"]
    counter = f'<div class="counter">{i}/{n}</div>'
    if kind == "cover":
        return (f'<div class="slide cover"><div class="brand">{e(t["brand_name"])}</div>'
                f'<div class="rule"></div><h1>{e(s["title"])}</h1>'
                f'<div class="swipe">Swipe karein &rarr;</div>{counter}</div>')
    if kind == "cta":
        body = f'<p>{e(s["body"])}</p>' if s.get("body") else ""
        return (f'<div class="slide cta"><div class="rule"></div><h2>{e(s["title"])}</h2>{body}'
                f'<div class="line">{e(t["cta_line"])}</div>{counter}</div>')
    bullets = "".join(f"<li>{e(b)}</li>" for b in s.get("bullets", []))
    ul = f"<ul>{bullets}</ul>" if bullets else ""
    body = f'<p class="body">{e(s["body"])}</p>' if s.get("body") else ""
    return (f'<div class="slide info"><div class="brand">{e(t["brand_name"])}</div>'
            f'<h2>{e(s["title"])}</h2>{ul}{body}{counter}</div>')


def build_carousel_html(post, tokens) -> str:
    n = len(post.slides)
    slides = "".join(_slide(s, i, n, tokens) for i, s in enumerate(post.slides, 1))
    fonts = ("https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@600;700;800"
             "&family=Inter:wght@400;500;600&display=swap")
    return (f'<!doctype html><html><head><meta charset="utf-8">'
            f'<link href="{fonts}" rel="stylesheet"><style>{_css(tokens)}</style></head>'
            f"<body>{slides}</body></html>")


def render_png(post, tokens, out_dir) -> list[Path]:
    from playwright.sync_api import sync_playwright

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    html = build_carousel_html(post, tokens)
    paths = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1080, "height": 1350})
        page.set_content(html, wait_until="networkidle")
        for i, el in enumerate(page.query_selector_all(".slide"), 1):
            path = out / f"slide-{i}.png"
            el.screenshot(path=str(path))
            paths.append(path)
        browser.close()
    return paths
```

Note: the f-string-free CSS uses `{name}` placeholders replaced manually, so literal CSS braces need no escaping.

- [ ] **Step 4: Run, expect PASS** — `pytest tests/test_render.py -v` → 5 passed (the slow test needs network for fonts; if offline it still passes using fallback fonts).

- [ ] **Step 5: Commit**

```bash
git add cxig/render.py tests/test_render.py
git commit -m "feat: carousel HTML builder and Playwright PNG renderer

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 6: Instagram Graph API client

Uses Instagram API with Instagram Login: base `https://graph.instagram.com/v23.0`, `me` as the account id. **Verify version/endpoints against https://developers.facebook.com/docs/instagram-platform/content-publishing/ during Task 10; change `API` only if Meta says so.**

**Files:**
- Create: `cxig/ig_client.py`
- Test: `tests/test_ig_client.py`

- [ ] **Step 1: Write failing tests** (`tests/test_ig_client.py`)

```python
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
        FakeResp({"id": "c1"}), FakeResp({"id": "c2"}), FakeResp({"id": "c3"}),   # children
        FakeResp({"id": "parent"}),                                               # carousel container
        FakeResp({"status_code": "FINISHED"}),                                    # poll
        FakeResp({"id": "media123"}),                                             # publish
    ])
    c = IGClient("TOKEN", session=s, sleep=lambda x: None)
    media_id = c.publish_carousel(["u1", "u2", "u3"], "cap")
    assert media_id == "media123"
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
```

- [ ] **Step 2: Run, expect FAIL** — `pytest tests/test_ig_client.py -v`

- [ ] **Step 3: Implement** (`cxig/ig_client.py`)

```python
import time
import requests

API = "https://graph.instagram.com/v23.0"
REFRESH_URL = "https://graph.instagram.com/refresh_access_token"


class IGError(RuntimeError):
    pass


class IGClient:
    def __init__(self, token, session=None, sleep=time.sleep, poll_tries=30, poll_every=5):
        self.token = token
        self.s = session or requests
        self.sleep = sleep
        self.poll_tries, self.poll_every = poll_tries, poll_every

    def _check(self, resp):
        data = resp.json()
        if resp.status_code >= 400 or "error" in data:
            msg = data.get("error", {}).get("message", f"HTTP {resp.status_code}")
            raise IGError(msg)
        return data

    def _post(self, path, **data):
        data["access_token"] = self.token
        return self._check(self.s.post(f"{API}/{path}", data=data, timeout=60))

    def _wait_finished(self, container_id):
        for _ in range(self.poll_tries):
            r = self._check(self.s.get(
                f"{API}/{container_id}",
                params={"fields": "status_code", "access_token": self.token}, timeout=60))
            status = r.get("status_code")
            if status == "FINISHED":
                return
            if status in ("ERROR", "EXPIRED"):
                raise IGError(f"container status {status}")
            self.sleep(self.poll_every)
        raise IGError("timed out waiting for container")

    def publish_carousel(self, image_urls, caption) -> str:
        children = [
            self._post("me/media", image_url=u, is_carousel_item="true")["id"]
            for u in image_urls
        ]
        parent = self._post("me/media", media_type="CAROUSEL",
                            children=",".join(children), caption=caption)["id"]
        self._wait_finished(parent)
        return self._post("me/media_publish", creation_id=parent)["id"]

    def refresh_token(self) -> str:
        r = self._check(self.s.get(
            REFRESH_URL,
            params={"grant_type": "ig_refresh_token", "access_token": self.token}, timeout=60))
        return r["access_token"]
```

- [ ] **Step 4: Run, expect PASS** — `pytest tests/test_ig_client.py -v` → 5 passed.

- [ ] **Step 5: Commit**

```bash
git add cxig/ig_client.py tests/test_ig_client.py
git commit -m "feat: Instagram Graph API client (carousel publish, token refresh)

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 7: Publish logic (pick due post, publish, mark status)

**Files:**
- Create: `cxig/publish.py`
- Test: `tests/test_publish.py`

- [ ] **Step 1: Write failing tests** (`tests/test_publish.py`)

```python
from pathlib import Path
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
    p = make(id="x")
    assert media_urls(p, "me/repo") == [
        f"https://raw.githubusercontent.com/me/repo/main/media/x/slide-{i}.png" for i in (1, 2, 3)]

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
    r = publish_due(q, "2026-12-01", "me/repo", c, url_ok=lambda u: True)
    assert r == "p1"
    p = load_post(q / "p1.json")
    assert p.status == "published" and p.ig_media_id == "media999"
    assert c.args[1] == "Hello\n\n#a #b"

def test_publish_failure_marks_failed(tmp_path):
    q = _setup(tmp_path)
    try:
        publish_due(q, "2026-12-01", "me/repo", FakeClient(fail=True), url_ok=lambda u: True)
    except RuntimeError:
        pass
    assert load_post(q / "p1.json").status == "failed"

def test_guard_violation_blocks_publish(tmp_path):
    q = _setup(tmp_path, caption="Sirf ₹45 per sq ft")
    c = FakeClient()
    try:
        publish_due(q, "2026-12-01", "me/repo", c, url_ok=lambda u: True)
    except ValueError as e:
        assert "guard" in str(e)
    assert c.args is None
    assert load_post(q / "p1.json").status == "approved"

def test_missing_media_blocks_publish(tmp_path):
    q = _setup(tmp_path)
    try:
        publish_due(q, "2026-12-01", "me/repo", FakeClient(), url_ok=lambda u: False)
    except FileNotFoundError:
        pass
    assert load_post(q / "p1.json").status == "approved"

def test_nothing_due_returns_none(tmp_path):
    q = _setup(tmp_path)
    assert publish_due(q, "2026-11-30", "me/repo", FakeClient(), url_ok=lambda u: True) is None
```

- [ ] **Step 2: Run, expect FAIL** — `pytest tests/test_publish.py -v`

- [ ] **Step 3: Implement** (`cxig/publish.py`)

```python
import requests
from pathlib import Path
from cxig.models import load_queue, save_post, validate_post
from cxig.guard import check_post


def pick_due(posts, today):
    due = [p for p in posts if p.status == "approved" and p.publish_date <= today]
    return min(due, key=lambda p: (p.publish_date, p.id)) if due else None


def media_urls(post, repo):
    base = f"https://raw.githubusercontent.com/{repo}/main/media/{post.id}"
    return [f"{base}/slide-{i}.png" for i in range(1, len(post.slides) + 1)]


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
    try:
        post.ig_media_id = client.publish_carousel(urls, caption)
    except Exception:
        post.status = "failed"
        save_post(post, path)
        raise
    post.status = "published"
    save_post(post, path)
    return post.id
```

- [ ] **Step 4: Run, expect PASS** — `pytest tests/test_publish.py -v` → 6 passed.

- [ ] **Step 5: Commit**

```bash
git add cxig/publish.py tests/test_publish.py
git commit -m "feat: publish next due approved post with guard + media checks

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 8: CLI

**Files:**
- Create: `cxig/cli.py`

- [ ] **Step 1: Implement** (`cxig/cli.py`)

```python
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
    from cxig.render import render_png
    tokens = json.loads(TOKENS.read_text(encoding="utf-8"))
    for p in load_queue(QUEUE_DIR):
        if a.id not in ("all", p.id):
            continue
        probs = validate_post(p) + check_post(p)
        if probs:
            print(f"skip {p.id}: {'; '.join(probs)}")
            continue
        render_png(p, tokens, Path("media") / p.id)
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
```

- [ ] **Step 2: Smoke test**

Run: `python -m cxig validate`
Expected: exits 0 with no output (queue empty).

- [ ] **Step 3: Commit**

```bash
git add cxig/cli.py
git commit -m "feat: cli with validate, render, publish, refresh

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
```

---

### Task 9: First three posts (content for owner review)

Facts used come only from the business docs (door-to-door, GST invoice, status updates every 3-4 days, rail for bulk/planning). **No numbers, no rates, no dates.** Owner must review before approving.

**Files:**
- Create: `content/queue/2026-12-01-tiles-rail-se-bhi.json`, `content/queue/2026-12-02-tiles-ke-upar-halka-maal.json`, `content/queue/2026-12-03-rail-vs-truck-honest.json`

- [ ] **Step 1: Create `content/queue/2026-12-01-tiles-rail-se-bhi.json`**

```json
{
  "id": "2026-12-01-tiles-rail-se-bhi",
  "type": "carousel",
  "topic": "rail freight exists for tiles",
  "slides": [
    {"kind": "cover", "title": "Morbi ke tiles ab railway se bhi aa sakte hain"},
    {"kind": "info", "title": "Zyada log yeh jaante hi nahi", "body": "Tiles ke liye aam taur par truck hi socha jaata hai. Par bulk maal ke liye rail ek seedha aur planned raasta hai."},
    {"kind": "info", "title": "Kaise kaam karta hai", "bullets": ["Morbi factory se maal pickup", "Railway container mein loading", "Train se aapke shehar tak", "Wahan se aapke godown tak delivery"]},
    {"kind": "info", "title": "Aapko kya milta hai", "bullets": ["Door-to-door, ek hi jagah se coordination", "GST invoice aur saare documents", "Har 3-4 din mein status update", "Deri ho to hum pehle bataate hain"]},
    {"kind": "info", "title": "Kiske liye theek hai", "body": "Jo dealer pehle se plan karke bulk mein maal mangwate hain. Jinhe turant chahiye, unke liye hum seedhi baat batayenge."},
    {"kind": "cta", "title": "Apne route ke baare mein poochiye", "body": "Siliguri, Patna, Guwahati, Dhamalgao."}
  ],
  "caption": "Morbi ke tiles ab railway se bhi aa sakte hain. Door-to-door, GST invoice ke saath, aur har 3-4 din mein update. Apne shehar ke liye poochna ho to bio ka WhatsApp link use karein.",
  "hashtags": ["#morbitiles", "#tilesdealer", "#railfreight", "#siliguri", "#patna", "#guwahati", "#containerexpress"],
  "status": "draft",
  "publish_date": "2026-12-01",
  "ig_media_id": null
}
```

- [ ] **Step 2: Create `content/queue/2026-12-02-tiles-ke-upar-halka-maal.json`**

```json
{
  "id": "2026-12-02-tiles-ke-upar-halka-maal",
  "type": "carousel",
  "topic": "add-on light cargo on top of tile container",
  "slides": [
    {"kind": "cover", "title": "Tiles ke upar aur kya bheja ja sakta hai?"},
    {"kind": "info", "title": "Container mein jagah bachti hai", "body": "Tiles bhaari hote hain, isliye container mein upar ki jagah aksar khaali reh jaati hai. Wahan halka maal aa sakta hai."},
    {"kind": "info", "title": "Kya-kya ja sakta hai", "bullets": ["Sanitaryware", "Cardboard boxes", "Disposable cutlery", "Dusre halke samaan"]},
    {"kind": "info", "title": "Fayda kya hai", "body": "Ek hi container, ek hi coordination. Aapko alag se doosra transport dhoondhna nahi padta."},
    {"kind": "info", "title": "Dhyan rakhne wali baat", "body": "Yeh maal ki kism aur container ki jagah par depend karta hai. Pehle enquiry karein, hum bata denge ki aapka maal fit hoga ya nahi."},
    {"kind": "cta", "title": "Apna maal batayiye", "body": "Hum dekhenge ki tiles ke saath kya jud sakta hai."}
  ],
  "caption": "Tiles ke container mein upar ki jagah ka use halke maal ke liye ho sakta hai: sanitaryware, cartons, disposable cutlery aur aur bhi. Fit hoga ya nahi, enquiry par batayenge.",
  "hashtags": ["#morbitiles", "#sanitaryware", "#railfreight", "#tilesdealer", "#logistics", "#containerexpress"],
  "status": "draft",
  "publish_date": "2026-12-02",
  "ig_media_id": null
}
```

- [ ] **Step 3: Create `content/queue/2026-12-03-rail-vs-truck-honest.json`**

```json
{
  "id": "2026-12-03-rail-vs-truck-honest",
  "type": "carousel",
  "topic": "honest rail vs truck",
  "slides": [
    {"kind": "cover", "title": "Rail ya truck: kaun kiske liye?"},
    {"kind": "info", "title": "Truck kab theek hai", "bullets": ["Turant chahiye", "Chhota ya kam maal", "Last-minute order"]},
    {"kind": "info", "title": "Rail kab theek hai", "bullets": ["Bulk maal", "Pehle se planning", "Ek hi coordinator se door-to-door"]},
    {"kind": "info", "title": "Hum kya alag karte hain", "body": "Hum rail ke saath jo kuch hota hai woh sambhalte hain: pickup, loading, documents, delivery. Aap ko baar-baar poochna nahi padta."},
    {"kind": "info", "title": "Seedhi baat", "body": "Rail sabke liye nahi hai. Agar aapke liye truck behtar hai, to hum wahi bataayenge."},
    {"kind": "cta", "title": "Pehle apna plan bataiye", "body": "Phir hum sahi raasta batayenge."}
  ],
  "caption": "Rail aur truck dono ki apni jagah hai. Bulk aur planned maal ke liye rail, turant ke liye truck. Apna case batayiye, hum seedhi salah denge.",
  "hashtags": ["#railfreight", "#truckvsrail", "#morbitiles", "#tilesdealer", "#logistics", "#containerexpress"],
  "status": "draft",
  "publish_date": "2026-12-03",
  "ig_media_id": null
}
```

- [ ] **Step 4: Validate, render, preview**

Run:
```bash
python -m cxig validate
python -m cxig render all
open media/2026-12-01-tiles-rail-se-bhi
```
Expected: `ok` for all 3 posts, "rendered" x3, Finder shows 6 PNGs (1080x1350). Open them and eyeball: text not clipped, nothing overlaps the counter. If a slide overflows, shorten that slide's text (do not shrink fonts globally).

- [ ] **Step 5: Commit (drafts + media)**

```bash
git add content media
git commit -m "content: first three draft carousels with rendered slides

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
git push
```

---

### Task 10: Meta setup (manual, owner + Claude guiding) and one live test post

No code. Goal: obtain `IG_TOKEN` and prove one real post works.

- [ ] **Step 1: Confirm account link.** Instagram app → Settings → Account type = Professional (Business). Facebook Page connection is **not** needed for the Instagram-Login flow, but confirm the account is Professional.

- [ ] **Step 2: Create Meta developer app.** Go to https://developers.facebook.com/apps → Create App → use case "Other" / "Business" → add product **Instagram** → choose "API setup with Instagram login". Keep the app in **Development mode** (own account needs no app review). Add your Instagram account as an **Instagram Tester** (App roles → Roles → Instagram Testers) and accept the invite in the Instagram app (Settings → Website permissions → Tester invites).

- [ ] **Step 3: Generate token.** In the app's Instagram → "API setup with Instagram login" → Generate access token for your account with permission `instagram_business_basic` and `instagram_business_content_publish`. Copy the token. (If the dashboard issues a short-lived token, exchange it: `GET https://graph.instagram.com/access_token?grant_type=ig_exchange_token&client_secret=<APP_SECRET>&access_token=<SHORT>` → long-lived, 60 days.) **Never paste the token into chat or commit it.**

- [ ] **Step 4: Verify docs match the client.** Open https://developers.facebook.com/docs/instagram-platform/content-publishing/ and confirm: endpoint `POST /<IG_ID>/media` accepts `is_carousel_item`, `media_type=CAROUSEL`, `children`; `POST /<IG_ID>/media_publish` takes `creation_id`; `me` works as id. If the version in `API` is outdated, update `cxig/ig_client.py:4` and re-run `pytest`.

- [ ] **Step 5: Store the secret.** Run (token typed by you at the prompt, not in chat):
```bash
gh secret set IG_TOKEN --repo Rashesh1/cx-instagram
```
Expected: `✓ Set Actions secret IG_TOKEN`.

- [ ] **Step 6: Local dry run**

```bash
export GITHUB_REPOSITORY=Rashesh1/cx-instagram
python -m cxig publish --dry-run --today 2026-12-01
```
Expected: `dry-run: nothing due` (all posts are still `draft`).

- [ ] **Step 7: Approve ONE post and publish it live from your machine** (first real post; confirm with owner before running).

Edit `content/queue/2026-12-01-tiles-rail-se-bhi.json`: `"status": "approved"`. Then:
```bash
git add -A && git commit -m "content: approve first post" && git push
export IG_TOKEN=<paste in your terminal only>
python -m cxig publish --today 2026-12-01
```
Expected: `published 2026-12-01-tiles-rail-se-bhi`; post visible on the Instagram profile within a minute. If Meta rejects `raw.githubusercontent.com` URLs (error about image fetch), fallback: serve media from GitHub Pages (`https://rashesh1.github.io/cx-instagram/media/...`) by enabling Pages on `main` and changing the base in `media_urls` (`cxig/publish.py`), with a matching test update.

- [ ] **Step 8: Commit the status change**

```bash
git add -A && git commit -m "content: first post published" && git push
```

---

### Task 11: GitHub Actions (daily publish + weekly token refresh)

**Files:**
- Create: `.github/workflows/publish.yml`, `.github/workflows/refresh-token.yml`

- [ ] **Step 1: Create `.github/workflows/publish.yml`**

```yaml
name: publish
on:
  schedule:
    - cron: "30 3 * * *"   # 09:00 IST daily
  workflow_dispatch:
permissions:
  contents: write
concurrency: publish
jobs:
  publish:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: pip install requests==2.32.3
      - name: Publish next due post
        env:
          IG_TOKEN: ${{ secrets.IG_TOKEN }}
          GITHUB_REPOSITORY: ${{ github.repository }}
        run: python -m cxig publish
      - name: Commit status change
        if: always()
        run: |
          git config user.name "cx-bot"
          git config user.email "cx-bot@users.noreply.github.com"
          git add content/queue
          git diff --cached --quiet || (git commit -m "bot: update post status" && git push)
```
Note: `if: always()` also records `failed` status when publishing raised, so a broken post is not retried daily. The job still shows red, and GitHub emails you on failure.

- [ ] **Step 2: Create `.github/workflows/refresh-token.yml`** (needs a PAT secret `GH_PAT` with `repo` scope, because the default token cannot write secrets)

```yaml
name: refresh-token
on:
  schedule:
    - cron: "0 4 * * 1"   # Mondays 09:30 IST
  workflow_dispatch:
jobs:
  refresh:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: pip install requests==2.32.3
      - name: Refresh and store new token
        env:
          IG_TOKEN: ${{ secrets.IG_TOKEN }}
          GH_TOKEN: ${{ secrets.GH_PAT }}
        run: |
          NEW=$(python -m cxig refresh)
          echo "::add-mask::$NEW"
          gh secret set IG_TOKEN --repo "$GITHUB_REPOSITORY" --body "$NEW"
```
Note: a long-lived token must be at least 24h old to refresh, and must not be expired, so the weekly run keeps it alive indefinitely.

- [ ] **Step 3: Create the PAT secret.** Owner creates a fine-grained or classic PAT with `repo` scope at https://github.com/settings/tokens, then:
```bash
gh secret set GH_PAT --repo Rashesh1/cx-instagram
```
(paste at the prompt, not in chat).

- [ ] **Step 4: Commit and push**

```bash
git add .github
git commit -m "ci: daily publish and weekly token refresh workflows

Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>"
git push
```

- [ ] **Step 5: Trigger both manually and verify**

```bash
gh workflow run refresh-token --repo Rashesh1/cx-instagram
gh workflow run publish --repo Rashesh1/cx-instagram
gh run list --repo Rashesh1/cx-instagram --limit 4
```
Expected: both runs `completed success`. `publish` logs `nothing due` unless a post is approved and due. If `refresh-token` errors because the token is younger than 24h, retry the next day.

- [ ] **Step 6: Approve the next two posts** (`2026-12-02`, `2026-12-03` → `"status": "approved"`), push, and confirm they publish on their dates via the cron.

---

## Self-Review

**Spec coverage**
- Architecture 1 (TASTE.md): Task 4. 2 (queue JSON): Task 2. 4 (guard): Task 3. 5 carousel renderer: Task 5. 7 publisher + token refresh: Tasks 6, 7, 11. Daily schedule: Task 11.
- Deferred by design, to later plans: reel renderer (spec 5), WhatsApp approval (spec 6), failure alerts to WhatsApp (spec 7), free-LLM writer, intel feed, autonomy ramp (spec 3, 8), growth plan (hashtag/keyword/bio). Plan 1 covers phases 1, 2 and 4-schedule of the spec's phase list; reels = Plan 2.
- Open items from the spec: Meta app review check = Task 10 Steps 2 and 4; Facebook Page link = Task 10 Step 1 (corrected: the Instagram-Login flow does not need a Page, to be confirmed in the docs at execution time).

**Placeholder scan:** none. Every code step has full code; commands include expected output.

**Type consistency:** `Post` fields used identically in `models.py`, tests (`make`) and `publish.py`; `check_post`, `validate_post`, `pick_due`, `media_urls`, `publish_due`, `IGClient.publish_carousel` / `refresh_token` names match across tasks.

**Known risks**
- Meta must be able to fetch `raw.githubusercontent.com`; fallback to GitHub Pages documented in Task 10 Step 7.
- Graph API version `v23.0` was not verified; Task 10 Step 4 checks it.
- Guard regexes are heuristic; they catch obvious violations, and the human approval gate is the real safety in this plan.
