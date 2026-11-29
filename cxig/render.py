from html import escape
from pathlib import Path

# Layout keeps all text inside the centre 1080x1080 square: Meta may crop
# carousel slides to the first slide's ratio (default 1:1).
SAFE_TOP, SAFE_BOTTOM = 135, 1215

CSS = """
*{box-sizing:border-box;margin:0}
body{background:#888}
.slide{width:1080px;height:1350px;position:relative;overflow:hidden;
  font-family:'{body}',system-ui,sans-serif;padding:170px 88px;display:flex;flex-direction:column}
h1,h2{font-family:'{head}',system-ui,sans-serif;font-weight:800;letter-spacing:-0.02em}
.cover,.cta{background:{navy};color:{cream};justify-content:flex-end}
.cover h1,.cta h2{font-size:92px;line-height:1.04}
.cover .brand,.info .brand{position:absolute;top:150px;left:88px;font-weight:700;letter-spacing:.18em;font-size:26px;color:{teal}}
.cover .swipe{margin-top:56px;font-size:30px;color:{teal};font-weight:600}
.rule{width:120px;height:6px;background:{teal};margin-bottom:48px}
.info{background:{cream};color:{navy};justify-content:center}
.info h2{font-size:72px;line-height:1.08;margin-bottom:56px}
.info ul{list-style:none;padding:0}
.info li{font-size:44px;line-height:1.3;padding:22px 0 22px 56px;position:relative;color:{ink}}
.info li::before{content:"";position:absolute;left:0;top:44px;width:24px;height:24px;border-radius:50%;background:{teal}}
.info p.body{font-size:44px;line-height:1.4;color:{ink}}
.counter{position:absolute;bottom:150px;right:88px;font-size:26px;opacity:.55}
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


_SAFE_JS = """([top, bottom]) => [...document.querySelectorAll('.slide')].map((s, i) => {
  const o = s.getBoundingClientRect().top;
  const bad = [...s.querySelectorAll('h1,h2,li,p,.line,.brand,.counter,.swipe')]
    .some(e => { const r = e.getBoundingClientRect(); return r.top - o < top || r.bottom - o > bottom; });
  return bad ? i + 1 : 0; }).filter(Boolean)"""


def _open(p, post, tokens):
    browser = p.chromium.launch()
    page = browser.new_page(viewport={"width": 1080, "height": 1350})
    page.set_content(build_carousel_html(post, tokens), wait_until="networkidle")
    page.evaluate("document.fonts.ready")  # fonts change line wraps; measure after load
    return browser, page


def unsafe_slides(post, tokens) -> list[int]:
    """1-based numbers of slides with text outside the square-crop safe zone."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser, page = _open(p, post, tokens)
        bad = page.evaluate(_SAFE_JS, [SAFE_TOP, SAFE_BOTTOM])
        browser.close()
    return bad


def render_jpg(post, tokens, out_dir) -> list[Path]:
    from playwright.sync_api import sync_playwright

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    with sync_playwright() as p:
        browser, page = _open(p, post, tokens)
        for i, el in enumerate(page.query_selector_all(".slide"), 1):
            path = out / f"slide-{i}.jpg"
            el.screenshot(path=str(path), type="jpeg", quality=90)
            paths.append(path)
        browser.close()
    return paths
