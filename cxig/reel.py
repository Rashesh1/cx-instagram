"""Reel renderer: one post -> 9:16 MP4 with photo motion, kinetic text, Hindi voiceover.

Each slide becomes a scene. A scene's length follows its voiceover (slide["say"], Devanagari,
spoken by a free Microsoft neural voice via edge-tts). On-screen captions use slide["cap"]
(Roman Hinglish). Frames are rendered deterministically (setT(t) in the page) and piped to ffmpeg.
"""
import asyncio
import json
import shutil
import re
import subprocess
import tempfile
from html import escape
from pathlib import Path

from cxig.render import FONTS, _css, _data_uri, _ph, rich, LOGO

W, H, FPS = 1080, 1920, 30
VOICE = "hi-IN-MadhurNeural"
PAD = 0.6  # pause at the end of each scene so the viewer can read
LINE_GAP = 0.12  # breath between lines inside a scene

REEL_CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{width:1080px;height:1920px;overflow:hidden;background:{bg};color:{fg};font-family:Archivo,sans-serif;
  background-image:linear-gradient(rgba(127,127,127,.07) 2px,transparent 2px),linear-gradient(90deg,rgba(127,127,127,.07) 2px,transparent 2px);background-size:54px 54px}
.scene{position:absolute;inset:0;opacity:0}
.ph{position:absolute;left:0;right:0;top:0;height:1120px;overflow:hidden}
.ph img{width:100%;height:100%;object-fit:cover;transform-origin:50% 40%}
.ph::after{content:'';position:absolute;inset:0;background:linear-gradient(180deg,rgba(14,22,38,.55) 0%,rgba(14,22,38,0) 18%,rgba(14,22,38,0) 52%,{bg} 98%)}
.bar{position:absolute;top:64px;left:60px;right:60px;display:flex;gap:10px;z-index:5}
.bar i{flex:1;height:7px;border-radius:4px;background:rgba(242,237,228,.35);overflow:hidden}
.bar i b{display:block;height:100%;width:0;background:{signal}}
.brand{position:absolute;top:100px;left:60px;display:flex;align-items:center;gap:16px;z-index:5;color:{paper};
  font-stretch:72%;font-weight:700;font-size:26px;letter-spacing:.16em;text-transform:uppercase}
.brand img{width:54px;height:54px;border-radius:12px;background:{white};padding:4px}
.txt{position:absolute;left:64px;right:150px;top:860px;bottom:390px;display:flex;flex-direction:column}  /* bottom 390px = Instagram's own UI */
.label{align-self:flex-start;font-stretch:72%;font-weight:700;font-size:26px;letter-spacing:.16em;text-transform:uppercase;background:{signal};color:{white};padding:10px 18px;border-radius:999px;margin-bottom:22px}
h1{font-family:Anton,sans-serif;font-weight:400;text-transform:uppercase;font-size:104px;line-height:1.0}
h1 em{font-family:'Libre Caslon Text',serif;font-style:italic;text-transform:none;color:{signal};letter-spacing:-.01em}
h1 mark{background:none;color:{signal}}
h1 .w{display:inline-block;opacity:0;margin-right:.22em}
.pts{list-style:none;margin-top:24px;flex:none}
.pts li{font-size:40px;font-weight:600;line-height:1.25;padding:12px 0;display:flex;gap:20px;opacity:0}
.pts li::before{content:'';flex:none;width:22px;height:22px;margin-top:14px;border-radius:50%;background:{signal}}
.cap{flex:none;margin-top:auto;font-size:44px;font-weight:700;line-height:1.3;padding-top:22px;border-top:3px solid rgba(127,127,127,.25)}
.cap span{opacity:.18}
.cap span.on{opacity:1}
.cap span.now{box-shadow:inset 0 -10px 0 {signal}}
"""

# Deterministic timeline: every visual state is a pure function of t.
JS = """
const S = %s;
const ease = x => 1 - Math.pow(1 - Math.min(Math.max(x, 0), 1), 4);
window.fit = () => {
  const steps = [[104, 40, 44], [92, 36, 42], [84, 33, 40], [76, 30, 38], [68, 28, 36]];
  const bad = [];
  document.querySelectorAll('.scene').forEach((sc, i) => {
    const txt = sc.querySelector('.txt'), ps = [...sc.querySelectorAll('.cap p')];
    const fits = () => ps.every(p => { ps.forEach(q => q.style.display = q === p ? 'block' : 'none');
                                       return txt.scrollHeight <= txt.clientHeight + 1; });
    let ok = false;
    for (const [h, pt, cp] of steps) {
      sc.querySelector('h1').style.fontSize = h + 'px';
      sc.querySelectorAll('.pts li').forEach(li => li.style.fontSize = pt + 'px');
      sc.querySelector('.cap').style.fontSize = cp + 'px';
      if (fits()) { ok = true; break; }
    }
    if (!ok) bad.push(i);
  });
  return bad;
};
window.setT = (t) => {
  S.forEach((s, i) => {
    const el = document.getElementById('s' + i), u = t - s.start;
    const vis = u >= -0.25 && u < s.dur;
    el.style.opacity = vis ? Math.min(ease((u + 0.25) / 0.35), u > s.dur - 0.2 ? (s.dur - u) / 0.2 : 1) : 0;
    if (!vis) return;
    el.querySelectorAll('.label, .cap').forEach(x => x.style.visibility = u < 0 ? 'hidden' : 'visible');
    const p = Math.max(u, 0) / s.dur;
    el.querySelector('.ph img').style.transform = `scale(${1.06 + 0.10 * p}) translateY(${-18 * p}px)`;
    el.querySelectorAll('h1 .w').forEach((w, k) => {
      const a = ease((u - 0.15 - k * 0.07) / 0.35);
      w.style.opacity = a; w.style.transform = `translateY(${(1 - a) * 40}px)`;
    });
    el.querySelectorAll('.pts li').forEach((li, k) => {
      const at = s.point_at ? s.point_at[k] : 0.8 + k * Math.max((s.dur - 1.8) / Math.max(s.npts, 1), 0.45);
      const a = ease((u - at) / 0.35);
      li.style.opacity = a; li.style.transform = `translateX(${(1 - a) * -30}px)`;
    });
    // caption = the line being spoken right now; words light up through that line
    const cur = s.lines.reduce((c, l, k) => (u >= l.start ? k : c), 0);
    el.querySelectorAll('.cap p').forEach((p, k) => {
      p.style.display = k === cur ? 'block' : 'none';
      if (k !== cur) return;
      const l = s.lines[k], ws = p.querySelectorAll('span');
      const x = Math.min(Math.max((u - l.start) / l.dur, 0), 0.999);
      let acc = 0; const total = [...ws].reduce((a, w) => a + w.textContent.length + 1, 0);
      ws.forEach(w => { const st = acc / total; acc += w.textContent.length + 1;
        w.className = x >= acc / total ? 'on' : (x >= st ? 'on now' : ''); });
    });
  });
  document.querySelectorAll('.bar i b').forEach((b, i) => {
    const s = S[i]; b.style.width = (Math.min(Math.max((t - s.start) / s.dur, 0), 1) * 100) + '%%';
  });
};
"""


def _points(s):
    k = s["kind"]
    if k == "photo":
        return [c["t"] for c in s.get("callouts", [])]
    if k == "steps":
        return [x["t"] for x in s.get("steps", [])]
    if k == "timeline":
        return [f'{x["when"]}: {x["t"]}' for x in s.get("stops", [])]
    if k in ("checklist",):
        return s.get("items", [])
    if k == "compare":
        hi = next((c for c in s["cols"] if c.get("hi")), s["cols"][-1])
        return hi["items"]
    if k == "grid":
        return [g["t"] for g in s.get("items", [])]
    if k == "stat":
        return [f'{s["number"]} {s.get("unit", "")}'.strip()]
    return [s["sub"]] if s.get("sub") else []


def _photo(s, fallback):
    if s.get("photo"):
        return s["photo"]
    for key in ("steps", "items", "cols", "stops"):
        for x in s.get(key, []):
            if isinstance(x, dict) and x.get("photo"):
                return x["photo"]
    return fallback


def _words_html(title):
    # wrap each word for staggered reveal; keep accent markup intact
    # honour the writer's line breaks, so "60-70 ton" never splits across lines
    # a marked phrase (*aur kya*, ==ek plan==) stays one token so its markup survives the split
    tok = re.compile(r"\*[^*]+\*\S*|==.+?==\S*|\S+")
    lines = [" ".join(f'<span class="w">{rich(w)}</span>' for w in tok.findall(line)) for line in title.split("\n")]
    return "<br>".join(lines)


def build_reel_html(post, tokens, scenes) -> str:
    dark = post.pillar == "news"
    t = dict(tokens, bg=tokens["night"] if dark else tokens["paper"], fg=tokens["paper"] if dark else tokens["ink"])
    css = REEL_CSS
    for k, v in t.items():
        if isinstance(v, str):
            css = css.replace("{" + k + "}", v)
    bars = "".join("<i><b></b></i>" for _ in scenes)
    body = ""
    for i, sc in enumerate(scenes):
        pts = "".join(f"<li>{escape(p)}</li>" for p in sc["points"])
        cap = "".join("<p>" + " ".join(f"<span>{escape(w)}</span>" for w in ln["cap"].split()) + "</p>"
                      for ln in sc["lines"])
        label = f'<div class="label">{escape(sc["label"])}</div>' if sc["label"] else ""
        body += (f'<div class="scene" id="s{i}"><div class="ph"><img src="{_ph(sc["photo"])}"></div>'
                 f'<div class="txt">{label}<h1>{_words_html(sc["title"])}</h1><ul class="pts">{pts}</ul>'
                 f'<div class="cap">{cap}</div></div></div>')
    meta = json.dumps([{"start": sc["start"], "dur": sc["dur"], "npts": len(sc["points"]), "point_at": sc["point_at"],
                        "lines": [{"start": ln["start"], "dur": ln["dur"]} for ln in sc["lines"]]} for sc in scenes])
    head = (f'<div class="bar">{bars}</div><div class="brand"><img src="{_data_uri(str(LOGO))}">'
            f'{escape(tokens["brand_name"])}</div>')
    return (f'<!doctype html><html><head><meta charset="utf-8"><link href="{FONTS}" rel="stylesheet">'
            f'<style>{css}</style></head><body>{head}{body}<script>{JS % meta}</script></body></html>')


async def _tts(text, out, voice):
    import edge_tts
    await edge_tts.Communicate(text, voice, rate="+15%").save(str(out))


def _duration(path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def trim_silence(path) -> float:
    """Cut TTS dead air at both ends (it made short lines sound chopped); returns new length."""
    tmp = Path(path).with_suffix(".trim.wav")
    edge = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(path), "-af",
                    f"{edge},areverse,{edge},areverse", "-ar", "44100", str(tmp)], check=True)
    Path(tmp).replace(path)
    return _duration(path)


def edge_synth(voice=VOICE):
    def synth(text, out):
        out = Path(out).with_suffix(".wav")
        mp3 = out.with_suffix(".mp3")
        asyncio.run(_tts(text, mp3, voice))
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3), str(out)], check=True)
        return trim_silence(out)
    return synth


GEMINI_MODEL = "gemini-3.8-flash-tts"
GEMINI_VOICE = "Sadaltager"  # "Knowledgeable"; try Achird (Friendly), Charon (Informative), Sulafat (Warm)
GEMINI_STYLE = ("Warm, confident Indian trader talking to a fellow tile dealer. Natural spoken Hindi, "
                "lively and sure, a little excited on questions, never salesy. Brisk pace.")
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
# free tier allows only 10 TTS requests a day: every voiced line is cached so re-renders cost nothing
VOICE_CACHE = Path(__file__).resolve().parent.parent / "media" / ".voicecache"


def gemini_key():
    import os
    key = os.environ.get("GEMINI_API_KEY")
    path = Path.home() / ".config" / "gemini-key"
    if not key and path.exists():
        key = path.read_text().strip()
    return key


def _find_audio(obj):
    """Base64 audio from an Interactions API response (shape varies; find the audio part)."""
    if isinstance(obj, dict):
        if obj.get("data") and (obj.get("type") == "audio" or "audio" in str(obj.get("mime_type", ""))):
            return obj["data"]
        for v in obj.values():
            hit = _find_audio(v)
            if hit:
                return hit
    elif isinstance(obj, list):
        for v in obj:
            hit = _find_audio(v)
            if hit:
                return hit
    return None


def _write_wav(raw: bytes, out):
    if raw[:4] == b"RIFF":
        Path(out).write_bytes(raw)
    else:  # raw 16-bit PCM, 24 kHz mono
        import wave
        with wave.open(str(out), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(raw)


def gemini_synth(voice=GEMINI_VOICE, style=GEMINI_STYLE, model=GEMINI_MODEL, session=None, sleep=None,
                 cache_dir=None):
    import base64, hashlib, re, shutil, time, requests
    key = gemini_key()
    if not key:
        raise RuntimeError("no Gemini key: save it to ~/.config/gemini-key (free at aistudio.google.com/apikey)")
    http, wait = session or requests, sleep or time.sleep
    cache = Path(cache_dir or VOICE_CACHE)

    def synth(text, out):
        out = Path(out).with_suffix(".wav")
        hit = cache / (hashlib.sha1(json.dumps([model, voice, style, text]).encode()).hexdigest() + ".wav")
        if hit.exists():
            shutil.copyfile(hit, out)
            return _duration(out)
        body = {"model": model,
                "input": [{"type": "user_input", "content": [{"type": "text", "text": text,
                           "annotations": [{"type": "speech_metadata", "style": style}]}]}],
                "response_format": {"type": "audio"},
                "generation_config": {"speech_config": [{"voice": voice}]}}
        for attempt in range(5):
            r = http.post(GEMINI_URL, json=body, timeout=120,
                          headers={"x-goog-api-key": key, "Content-Type": "application/json"})
            if r.status_code == 429:
                if re.search(r"per day|\d+h\d+m", r.text):  # daily quota: waiting won't help today
                    raise RuntimeError(f"Gemini free voice quota used up for today: {r.text[:300]}")
                wait(15 * (attempt + 1)); continue
            if r.status_code >= 400:
                raise RuntimeError(f"Gemini TTS {r.status_code}: {r.text[:300]}")
            data = _find_audio(r.json())
            if not data:
                raise RuntimeError(f"Gemini TTS returned no audio: {str(r.json())[:300]}")
            _write_wav(base64.b64decode(data), out)
            d = trim_silence(out)
            cache.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(out, hit)
            return d
        raise RuntimeError("Gemini TTS still rate-limited after 5 tries")
    return synth


def default_synth():
    """Gemini voice (owner's choice). Edge voice only as a labelled fallback when no key is set."""
    if gemini_key():
        return gemini_synth()
    print("warning: no Gemini key, using the basic Microsoft voice")
    return edge_synth()


def _lines(slide):
    """Spoken lines of a slide: `voice` [{say, cap, show?}] or a single `say` + `cap`."""
    if slide.get("voice"):
        return slide["voice"]
    if slide.get("say"):
        return [{"say": slide["say"], "cap": slide.get("cap", "")}]
    return []


def plan_scenes(post, workdir, voice=VOICE, synth=None):
    """Voice every line separately and lay scenes on a timeline (slides without lines are skipped)."""
    synth = synth or default_synth()
    scenes, t, last_photo, n = [], 0.0, None, 0
    for i, s in enumerate(post.slides):
        spoken = _lines(s)
        if not spoken:
            continue
        lines, u = [], 0.0
        for ln in spoken:
            audio = Path(workdir) / f"v{n}.wav"; n += 1
            d = synth(ln["say"], audio) + LINE_GAP
            line = {"start": u, "dur": d, "cap": ln.get("cap", ""), "audio": audio}
            if "show" in ln:
                line["show"] = ln["show"]
            lines.append(line); u += d
        points = _points(s)[:5]  # auto-fit (window.fit) shrinks text so these stay inside the safe box
        shows = [ln for ln in lines if "show" in ln]
        point_at = None
        if shows:  # only points the voice reads; point k appears when its line starts
            points = points[:max(ln["show"] for ln in shows)]
            point_at = [next((ln["start"] for ln in shows if ln["show"] >= k), u) for k in range(1, len(points) + 1)]
        last_photo = _photo(s, last_photo)
        if last_photo is None:
            raise ValueError(f"slide {i + 1} has no photo to show in the reel")
        dur = u + PAD
        scenes.append({"start": t, "dur": dur, "lines": lines, "point_at": point_at, "photo": last_photo,
                       "title": s["title"], "label": s.get("label", ""), "points": points})
        t += dur
    if not scenes:
        raise ValueError("no slide has spoken lines (`voice` or `say`); nothing to voice")
    return scenes


def render_reel(post, tokens, out_path, voice=VOICE, music=None, synth=None) -> Path:
    from playwright.sync_api import sync_playwright

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        scenes = plan_scenes(post, tmp, voice, synth)
        total = scenes[-1]["start"] + scenes[-1]["dur"]
        # audio: each line padded to its scene length, then concatenated
        ins, flt, k = [], [], 0
        for sc in scenes:
            for j, ln in enumerate(sc["lines"]):
                slot = ln["dur"] + (PAD if j == len(sc["lines"]) - 1 else 0)
                ins += ["-i", str(ln["audio"])]
                flt.append(f"[{k}:a]aresample=48000,apad,atrim=0:{slot:.3f}[a{k}]"); k += 1
        flt.append("".join(f"[a{i}]" for i in range(k)) + f"concat=n={k}:v=0:a=1[voice]")
        mix = "[voice]"
        if music:  # optional royalty-free bed, kept low under the voice
            ins += ["-stream_loop", "-1", "-i", str(music)]
            flt.append(f"[{k}:a]volume=0.12,atrim=0:{total:.3f}[bg];[voice][bg]amix=inputs=2:duration=first[mix]")
            mix = "[mix]"
        voice_wav = Path(tmp) / "voice.m4a"
        subprocess.run(["ffmpeg", "-y", "-v", "error", *ins, "-filter_complex", ";".join(flt), "-map", mix,
                        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", str(voice_wav)], check=True)
        part = Path(tmp) / "reel.mp4"  # write aside; a failed or interrupted render never clobbers the last good reel
        enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-framerate", str(FPS),
                                "-i", "-", "-i", str(voice_wav), "-c:v", "libx264",
                                # Instagram re-compresses: upload high quality, standard TV range, BT.709 tags
                                "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p",
                                "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709",
                                "-color_trc", "bt709", "-profile:v", "high", "-preset", "slow", "-crf", "16",
                                "-c:a", "copy", "-shortest",
                                "-movflags", "+faststart", str(part)], stdin=subprocess.PIPE)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": W, "height": H})
            page.set_content(build_reel_html(post, tokens, scenes), wait_until="networkidle")
            page.evaluate("document.fonts.ready")
            bad = page.evaluate("fit()")
            if bad:  # text would run into Instagram's buttons or overlap: shorten the slide copy
                raise ValueError(f"reel text does not fit on scene(s) {[b + 1 for b in bad]}: shorten title, points or caption")
            for f in range(int(total * FPS)):
                page.evaluate(f"setT({f / FPS})")
                enc.stdin.write(page.screenshot(type="jpeg", quality=88))
            browser.close()
        enc.stdin.close()
        if enc.wait() != 0:
            raise RuntimeError("ffmpeg failed to encode the reel")
        got = _duration(part)
        if abs(got - total) > 0.5:
            raise RuntimeError(f"reel came out {got:.1f}s, expected {total:.1f}s; not saved")
        shutil.move(str(part), out_path)
    return out_path
