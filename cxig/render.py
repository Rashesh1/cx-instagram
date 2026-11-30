"""Carousel renderer: "Rail Ledger" system (see brand/TASTE.md)."""
import base64
import re
from functools import lru_cache
from html import escape
from pathlib import Path

PHOTO_DIR = Path("assets/photos")
LOGO = Path("assets/logo-mark.png")
EDGE = 60  # text must stay this far inside every slide edge

# Anton = container-stencil headlines; Archivo = signage grotesque (body, condensed labels);
# Libre Caslon italic = old trade-ledger accent word. (Inter/Instrument/mono dropped as AI-default faces.)
FONTS = ("https://fonts.googleapis.com/css2?family=Anton&family=Archivo:wdth,wght@62..125,400..800"
         "&family=Libre+Caslon+Text:ital@0;1&display=swap")

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{background:#777}
.slide{width:1080px;height:1350px;position:relative;overflow:hidden;color:{ink};font-family:Archivo,sans-serif;
  background:{paper};background-image:linear-gradient(rgba(18,33,63,.045) 2px,transparent 2px),
  linear-gradient(90deg,rgba(18,33,63,.045) 2px,transparent 2px);background-size:54px 54px}
.mono{font-family:Archivo,sans-serif;font-stretch:72%;text-transform:uppercase;letter-spacing:.14em}
.hdr,.ftr{position:absolute;left:72px;right:72px;display:flex;align-items:center;justify-content:space-between;
  font-family:Archivo,sans-serif;font-stretch:72%;font-size:21px;font-weight:500;letter-spacing:.14em;text-transform:uppercase;z-index:5}
.hdr{top:52px;padding-bottom:20px;border-bottom:2px solid rgba(18,33,63,.16)}
.ftr{bottom:52px;padding-top:20px;border-top:2px solid rgba(18,33,63,.16)}
.hdr .brand{display:flex;align-items:center;gap:16px;font-weight:700}
.hdr .brand img{width:46px;height:46px;border-radius:10px;background:{white};padding:3px}
.hdr .meta{display:flex;gap:28px;opacity:.75}
.ftr .save{display:flex;align-items:center;gap:12px;opacity:.75}
.ftr .go{width:62px;height:62px;border-radius:50%;background:{ink};color:{paper};display:grid;place-items:center;font-size:30px;font-family:Archivo}
.dark{color:{paper}}
.dark .hdr,.dark .ftr{border-color:rgba(242,237,228,.28)}
.dark .ftr .go{background:{signal};color:{white}}
.dark .label{color:{paper};opacity:.9}
.content{position:absolute;top:150px;bottom:150px;left:72px;right:72px;display:flex;flex-direction:column}
h1{font-family:Anton,sans-serif;text-transform:uppercase;font-weight:400;font-size:112px;line-height:1;letter-spacing:.005em}
h2{font-family:Anton,sans-serif;text-transform:uppercase;font-weight:400;font-size:84px;line-height:1.02}
h1 em,h2 em{font-family:'Libre Caslon Text',serif;font-style:italic;text-transform:none;font-weight:400;color:{signal};font-size:1.02em;letter-spacing:-.01em}
h1 mark,h2 mark{background:none;color:{signal}}
.label{font-family:Archivo,sans-serif;font-stretch:72%;font-size:22px;font-weight:700;letter-spacing:.16em;text-transform:uppercase;color:{signal};margin-bottom:22px}
.sub{font-size:36px;line-height:1.35;font-weight:500;margin-top:24px;opacity:.82;max-width:880px}
.body{font-size:34px;line-height:1.38;font-weight:500;opacity:.85}
.card{position:relative;border-radius:28px;overflow:hidden;box-shadow:0 24px 60px rgba(18,33,63,.22);background:#ccc}
.card>img.ph{width:100%;height:100%;object-fit:cover;display:block}
.pills{position:absolute;left:28px;bottom:28px;display:flex;flex-wrap:wrap;gap:12px;right:28px}
.pill{font-family:Archivo,sans-serif;font-stretch:72%;font-size:20px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;
  background:{ink};color:{paper};padding:12px 18px;border-radius:999px}
.pill.alt{background:{signal};color:{white}}
.dot{position:absolute;width:54px;height:54px;border-radius:50%;background:{signal};color:{white};font:700 26px Archivo;
  display:grid;place-items:center;border:4px solid {white};transform:translate(-50%,-50%);box-shadow:0 6px 18px rgba(0,0,0,.3)}
/* news pillar: dark editorial so the feed alternates */
.news{background-color:{night};color:{paper};background-image:linear-gradient(rgba(242,237,228,.05) 2px,transparent 2px),
  linear-gradient(90deg,rgba(242,237,228,.05) 2px,transparent 2px)}
.news .hdr,.news .ftr{border-color:rgba(242,237,228,.22)}
.news .ftr .go{background:{signal};color:{white}}
.news .step,.news .col{background:rgba(242,237,228,.07);border-color:rgba(242,237,228,.12)}
.news .col li{border-color:rgba(242,237,228,.1)}.news .col li::before{color:{paper}}
.news .chat{background:#1A2436}.news .bubble.us{background:#243049;color:{paper}}.news .bubble.me{color:{ink}}
.news .card{box-shadow:0 24px 60px rgba(0,0,0,.45)}
.news.stat .unit{color:{paper}}
.news .src{font-family:Archivo,sans-serif;font-stretch:72%;font-size:19px;letter-spacing:.1em;text-transform:uppercase;opacity:.55;margin-top:18px}
/* cover: full-bleed photo */
.cover-photo>img.bg{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.cover-photo .shade{position:absolute;inset:0;background:linear-gradient(180deg,rgba(14,22,38,.55) 0%,rgba(14,22,38,0) 26%,rgba(14,22,38,.15) 45%,rgba(14,22,38,.93) 78%)}
.cover-photo .content{justify-content:flex-end}
.cover-photo .pills{position:static;margin-bottom:30px}
.cover-photo h1{font-size:120px}
/* cover: paper + photo card */
.cover-card .card{flex:1;margin-top:40px}
/* photo slide */
.photo .card{flex:1;margin:34px 0 30px}
.callouts{display:grid;grid-template-columns:repeat(3,1fr);gap:22px}
.callouts .c{display:flex;gap:14px;font-size:27px;line-height:1.3;font-weight:600}
.callouts .n{flex:none;width:40px;height:40px;border-radius:50%;background:{signal};color:{white};font:700 20px Archivo;display:grid;place-items:center}
/* steps */
.steps{margin-top:40px;flex:1;display:flex;flex-direction:column;justify-content:space-between;gap:24px}
.step{flex:1;display:flex;align-items:center;gap:28px;background:rgba(255,255,255,.72);border:2px solid rgba(18,33,63,.08);border-radius:24px;padding:16px 22px 16px 16px}
.step img{width:190px;height:190px;border-radius:16px;object-fit:cover;flex:none}
.step .num{font-family:Anton;font-size:84px;color:{signal};width:80px;flex:none;text-align:center}
.step .t{font-size:42px;font-weight:700;line-height:1.15}
.step .d{font-size:31px;line-height:1.3;opacity:.75;margin-top:6px}
/* stat */
.stat .num{font-family:Anton;font-size:300px;line-height:.9;color:{signal};margin-top:10px}
.stat .unit{font-family:'Libre Caslon Text';font-style:italic;font-size:64px;margin-left:12px;color:{ink}}
.stat .card{flex:1;margin-top:32px}
/* grid */
.grid{flex:1;min-height:0;display:grid;grid-template-columns:1.3fr 1fr;grid-template-rows:1fr 1fr;gap:20px;margin-top:34px}
.grid .card:first-child{grid-row:span 2}
.grid .card{min-height:0}.grid .card>img.ph{position:absolute;inset:0}
/* compare */
.cmp{flex:1;min-height:0;display:grid;grid-template-columns:1fr 1fr;gap:22px;margin-top:34px}
.col{background:rgba(255,255,255,.78);border:2px solid rgba(18,33,63,.1);border-radius:26px;overflow:hidden;display:flex;flex-direction:column;min-height:0}
.col.hi{border:3px solid {signal}}
.col>img{flex:1 1 0;min-height:0;width:100%;object-fit:cover}
.col h3{font-family:Anton,sans-serif;font-weight:400;text-transform:uppercase;font-size:58px;padding:22px 26px 8px}
.col .when{font-family:Archivo,sans-serif;font-stretch:72%;font-size:19px;letter-spacing:.14em;text-transform:uppercase;opacity:.6;padding:0 26px 10px}
.col ul{list-style:none}
.col li{font-size:31px;line-height:1.3;font-weight:600;padding:15px 26px;border-top:2px solid rgba(18,33,63,.08);display:flex;gap:14px}
.col li::before{content:'→';color:{ink};opacity:.5;flex:none}
.col.hi li::before{color:{signal};opacity:1}
/* timeline: a railway track, each event a station */
.tl{position:relative;margin-top:44px;flex:1;min-height:0;display:flex;flex-direction:column;justify-content:space-between;padding-left:92px}
.tl .track{position:absolute;left:14px;top:6px;bottom:6px;width:36px;opacity:.38;
  background:linear-gradient(90deg,currentColor 0 4px,transparent 4px 32px,currentColor 32px 36px),
  repeating-linear-gradient(180deg,transparent 0 20px,currentColor 20px 25px)}
.stop{position:relative;display:flex;align-items:center;gap:24px}
.stop .pin{position:absolute;left:-78px;top:50%;width:36px;height:36px;margin-top:-18px;border-radius:50%;background:{paper};border:6px solid {ink}}
.news .stop .pin{background:{night};border-color:{paper}}
.stop.now .pin{background:{signal};border-color:{signal};box-shadow:0 0 0 10px rgba(232,98,44,.22)}
.stop .when{font-family:Archivo,sans-serif;font-stretch:72%;font-weight:700;font-size:23px;letter-spacing:.16em;text-transform:uppercase;color:{signal};margin-bottom:6px}
.stop .t{font-size:38px;font-weight:700;line-height:1.12}
.stop .d{font-size:29px;line-height:1.3;opacity:.74;margin-top:6px}
.stop img{width:150px;height:150px;border-radius:18px;object-fit:cover;flex:none;margin-left:auto}
/* checklist: ruled rows, no cards */
.chk-photo{height:220px;margin-top:30px;flex:none}
.chk{list-style:none;margin-top:22px}
.chk li{display:flex;gap:26px;align-items:center;font-size:33px;line-height:1.22;font-weight:600;padding:17px 0;border-top:2px solid rgba(18,33,63,.14)}
.news .chk li{border-color:rgba(242,237,228,.16)}
.chk li::before{content:'';flex:none;width:44px;height:44px;border-radius:10px;border:4px solid {signal}}
.verdict{margin-top:auto;font-family:Anton,sans-serif;text-transform:uppercase;font-size:52px;line-height:1.04;padding-top:22px;border-top:6px solid {ink}}
.news .verdict{border-color:{paper}}
.verdict em{font-family:'Libre Caslon Text',serif;font-style:italic;text-transform:none;color:{signal}}
/* cta */
.chat{margin-top:40px;background:{white};border-radius:28px;box-shadow:0 24px 60px rgba(18,33,63,.18);padding:30px;display:flex;flex-direction:column;gap:18px}
.chat .who{font-family:Archivo,sans-serif;font-stretch:72%;font-size:20px;letter-spacing:.14em;text-transform:uppercase;opacity:.6}
.bubble{max-width:78%;font-size:31px;line-height:1.35;padding:18px 24px;border-radius:24px}
.bubble.me{align-self:flex-end;background:#DCF5E3;border-bottom-right-radius:6px}
.bubble.us{align-self:flex-start;background:{paper};border-bottom-left-radius:6px}
.cta .card{flex:1;margin-top:28px}
.cta .go-line{margin-top:28px;display:inline-flex;align-self:flex-start;align-items:center;gap:16px;background:{signal};color:{white};
  font-family:Archivo,sans-serif;font-stretch:72%;font-weight:700;font-size:26px;letter-spacing:.12em;text-transform:uppercase;padding:22px 30px;border-radius:999px}
"""

KINDS = {"cover", "photo", "steps", "stat", "grid", "compare", "timeline", "checklist", "cta"}
_NON_TEXT = {"kind", "variant", "photo", "at"}


def text_values(obj):
    """Every human-visible string in a slide (guard reads these)."""
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, list):
        for x in obj:
            yield from text_values(x)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k not in _NON_TEXT:
                yield from text_values(v)


def photo_names(obj):
    """Every photo name used anywhere in a slide (steps, grid items, compare columns)."""
    if isinstance(obj, dict):
        own = [obj["photo"]] if obj.get("photo") else []
        return own + [n for k, v in obj.items() if k != "photo" for n in photo_names(v)]
    if isinstance(obj, list):
        return [n for x in obj for n in photo_names(x)]
    return []


@lru_cache(maxsize=None)
def _photo_index() -> dict:
    """stem -> path for every photo in the library (assets/photos/<pillar>/<cat>/<stem>.jpg)."""
    return {p.stem: p for p in sorted(PHOTO_DIR.rglob("*.jpg"))}


def photo_path(name):
    p = _photo_index().get(name)
    if p is None:
        raise FileNotFoundError(f"photo not in library: {name}")
    return p


def missing_photos(post):
    return sorted({n for s in post.slides for n in photo_names(s) if n not in _photo_index()})


@lru_cache(maxsize=None)
def _data_uri(path: str) -> str:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"photo not found: {p}")
    kind = "png" if p.suffix == ".png" else "jpeg"
    return f"data:image/{kind};base64," + base64.b64encode(p.read_bytes()).decode()


def _ph(name):
    return _data_uri(str(photo_path(name)))


def rich(s: str) -> str:
    """Escape first, then *serif accent* and ==signal== markup."""
    s = escape(s)
    s = re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)
    s = re.sub(r"==(.+?)==", r"<mark>\1</mark>", s)
    return s.replace("\n", "<br>")


def _css(t):
    out = CSS
    for k in ("paper", "ink", "signal", "teal", "night", "white"):
        out = out.replace("{" + k + "}", t[k])
    return out


BOOKMARK = ('<svg width="22" height="26" viewBox="0 0 22 26" fill="none" stroke="currentColor" stroke-width="2.4">'
            '<path d="M2 2h18v22l-9-6-9 6z"/></svg>')


def _frame(i, n, t, last, tag, action):
    e = escape
    hdr = (f'<div class="hdr"><div class="brand"><img src="{_data_uri(str(LOGO))}">{e(t["brand_name"])}</div>'
           f'<div class="meta"><span>{e(tag)}</span><span>{i:02d}/{n:02d}</span></div></div>')
    left = e(action) if last else "Save for later"
    ftr = (f'<div class="ftr"><div class="save">{BOOKMARK}<span>{left}</span></div>'
           f'<div class="go">{"↗" if last else "→"}</div></div>')
    return hdr, ftr


def _pills(s):
    return "".join(f'<span class="pill{" alt" if k == 0 else ""}">{escape(p)}</span>'
                   for k, p in enumerate(s.get("pills", [])))


def _label(s):
    return f'<div class="label">{escape(s["label"])}</div>' if s.get("label") else ""


def _slide(s, i, n, t, pillar="service"):
    kind = s["kind"]
    action = s.get("action") or t["cta_line"]  # CTA ladder: save / share / follow / WhatsApp
    hdr, ftr = _frame(i, n, t, i == n, t["news_tag"] if pillar == "news" else t["route_tag"], action)
    sub = f'<p class="sub">{rich(s["sub"])}</p>' if s.get("sub") else ""
    body = f'<p class="body">{rich(s["body"])}</p>' if s.get("body") else ""
    if kind == "cover" and s.get("variant", "photo") == "photo":
        pills = f'<div class="pills">{_pills(s)}</div>' if s.get("pills") else ""
        return (f'<div class="slide cover-photo dark"><img class="bg" src="{_ph(s["photo"])}"><div class="shade"></div>{hdr}'
                f'<div class="content">{pills}{_label(s)}<h1>{rich(s["title"])}</h1>{sub}</div>{ftr}</div>')
    if kind == "cover":
        return (f'<div class="slide cover-card">{hdr}<div class="content">{_label(s)}<h1>{rich(s["title"])}</h1>{sub}'
                f'<div class="card"><img class="ph" src="{_ph(s["photo"])}"><div class="pills">{_pills(s)}</div></div>'
                f'</div>{ftr}</div>')
    if kind == "photo":
        dots, notes = "", ""
        for k, c in enumerate(s.get("callouts", []), 1):
            if c.get("at"):
                dots += f'<div class="dot" style="left:{c["at"][0]}%;top:{c["at"][1]}%">{k}</div>'
            notes += f'<div class="c"><span class="n">{k}</span><span>{escape(c["t"])}</span></div>'
        return (f'<div class="slide photo">{hdr}<div class="content">{_label(s)}<h2>{rich(s["title"])}</h2>'
                f'<div class="card"><img class="ph" src="{_ph(s["photo"])}">{dots}<div class="pills">{_pills(s)}</div></div>'
                f'<div class="callouts">{notes}</div></div>{ftr}</div>')
    if kind == "steps":
        rows = ""
        for k, st in enumerate(s["steps"], 1):
            img = f'<img src="{_ph(st["photo"])}">' if st.get("photo") else ""
            d = f'<div class="d">{escape(st["d"])}</div>' if st.get("d") else ""
            rows += f'<div class="step"><div class="num">{k}</div>{img}<div><div class="t">{escape(st["t"])}</div>{d}</div></div>'
        return (f'<div class="slide steps-s">{hdr}<div class="content">{_label(s)}<h2>{rich(s["title"])}</h2>'
                f'<div class="steps">{rows}</div></div>{ftr}</div>')
    if kind == "stat":
        unit = f'<span class="unit">{escape(s["unit"])}</span>' if s.get("unit") else ""
        card = f'<div class="card"><img class="ph" src="{_ph(s["photo"])}"><div class="pills">{_pills(s)}</div></div>' if s.get("photo") else ""
        return (f'<div class="slide stat">{hdr}<div class="content">{_label(s)}<div class="num">{escape(s["number"])}{unit}</div>'
                f'<h2>{rich(s["title"])}</h2>{body}{card}</div>{ftr}</div>')
    if kind == "grid":
        cells = "".join(f'<div class="card"><img class="ph" src="{_ph(g["photo"])}"><div class="pills">'
                        f'<span class="pill">{escape(g["t"])}</span></div></div>' for g in s["items"])
        return (f'<div class="slide grid-s">{hdr}<div class="content">{_label(s)}<h2>{rich(s["title"])}</h2>'
                f'<div class="grid">{cells}</div></div>{ftr}</div>')
    if kind == "compare":
        cols = ""
        for c in s["cols"]:
            img = f'<img src="{_ph(c["photo"])}">' if c.get("photo") else ""
            when = f'<div class="when">{escape(c["when"])}</div>' if c.get("when") else ""
            items = "".join(f"<li>{escape(x)}</li>" for x in c["items"])
            cols += f'<div class="col{" hi" if c.get("hi") else ""}">{img}<h3>{escape(c["name"])}</h3>{when}<ul>{items}</ul></div>'
        return (f'<div class="slide compare">{hdr}<div class="content">{_label(s)}<h2>{rich(s["title"])}</h2>'
                f'<div class="cmp">{cols}</div></div>{ftr}</div>')
    if kind == "timeline":
        stops = ""
        for st in s["stops"]:
            img = f'<img src="{_ph(st["photo"])}">' if st.get("photo") else ""
            d = f'<div class="d">{escape(st["d"])}</div>' if st.get("d") else ""
            stops += (f'<div class="stop{" now" if st.get("now") else ""}"><div class="pin"></div><div>'
                      f'<div class="when">{escape(st["when"])}</div><div class="t">{escape(st["t"])}</div>{d}</div>{img}</div>')
        return (f'<div class="slide timeline">{hdr}<div class="content">{_label(s)}<h2>{rich(s["title"])}</h2>'
                f'<div class="tl"><div class="track"></div>{stops}</div></div>{ftr}</div>')
    if kind == "checklist":
        ph = f'<div class="card chk-photo"><img class="ph" src="{_ph(s["photo"])}"></div>' if s.get("photo") else ""
        items = "".join(f"<li>{escape(x)}</li>" for x in s["items"])
        verdict = f'<div class="verdict">{rich(s["verdict"])}</div>' if s.get("verdict") else ""
        return (f'<div class="slide checklist">{hdr}<div class="content">{_label(s)}<h2>{rich(s["title"])}</h2>{ph}'
                f'<ul class="chk">{items}</ul>{verdict}</div>{ftr}</div>')
    if kind == "cta":
        chat = ""
        if s.get("chat"):
            bub = "".join(f'<div class="bubble {"me" if k % 2 == 0 else "us"}">{escape(m)}</div>'
                          for k, m in enumerate(s["chat"]))
            chat = f'<div class="chat"><div class="who">Aap · {escape(t["brand_name"])}</div>{bub}</div>'
        card = f'<div class="card"><img class="ph" src="{_ph(s["photo"])}"></div>' if s.get("photo") else ""
        return (f'<div class="slide cta">{hdr}<div class="content">{_label(s)}<h1>{rich(s["title"])}</h1>{sub}{chat}{card}'
                f'<div class="go-line">{escape(action)} →</div></div>{ftr}</div>')
    raise ValueError(f"unknown slide kind {kind!r}")


def build_carousel_html(post, tokens) -> str:
    n = len(post.slides)
    pillar = getattr(post, "pillar", "service")
    slides = "".join(_slide(s, i, n, tokens, pillar) for i, s in enumerate(post.slides, 1))
    if pillar == "news":  # every slide gets the dark editorial theme
        slides = slides.replace('<div class="slide ', '<div class="slide news ')
    return (f'<!doctype html><html><head><meta charset="utf-8"><link href="{FONTS}" rel="stylesheet">'
            f'<style>{_css(tokens)}</style></head><body>{slides}</body></html>')


# A slide fails if visible text leaves the edge margin or the content box overflows.
_SAFE_JS = """(edge) => [...document.querySelectorAll('.slide')].map((s, i) => {
  const o = s.getBoundingClientRect();
  const out = [...s.querySelectorAll('h1,h2,h3,p,li,.label,.pill,.c,.step,.stop,.verdict,.bubble,.num,.go-line,.hdr,.ftr')].some(e => {
    const r = e.getBoundingClientRect();
    return r.left - o.left < edge - 1 || o.right - r.right < edge - 1 || r.top - o.top < 40 || o.bottom - r.bottom < 40; });
  const c = s.querySelector('.content'), cr = c && c.getBoundingClientRect();
  const over = c && [...c.children].some(k => { const r = k.getBoundingClientRect();
    return r.bottom > cr.bottom + 4 || r.top < cr.top - 4 || r.right > cr.right + 4; });
  return out || over ? i + 1 : 0; }).filter(Boolean)"""


def _open(p, post, tokens):
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1080, "height": 1350})
    page.set_content(build_carousel_html(post, tokens), wait_until="networkidle")
    page.evaluate("document.fonts.ready")  # fonts change line wraps; measure after load
    return browser, page


def unsafe_slides(post, tokens) -> list[int]:
    """1-based numbers of slides whose text overflows or sits too near an edge."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser, page = _open(p, post, tokens)
        bad = page.evaluate(_SAFE_JS, EDGE)
        browser.close()
    return bad


def render_jpg(post, tokens, out_dir) -> list[Path]:
    from playwright.sync_api import sync_playwright

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("slide-*.jpg"):  # a shorter re-render must not leave stale slides behind
        old.unlink()
    paths = []
    with sync_playwright() as p:
        browser, page = _open(p, post, tokens)
        for i, el in enumerate(page.query_selector_all(".slide"), 1):
            path = out / f"slide-{i}.jpg"
            el.screenshot(path=str(path), type="jpeg", quality=90)
            paths.append(path)
        browser.close()
    return paths
