# Design: "Rail Ledger"

Instagram/Facebook carousels at 1080×1350 (4:5). Rendered by `cxig/render.py` from post JSON; tokens in `brand/tokens.json`. Rules for writers live in `brand/TASTE.md`.

## Scene
A tile dealer in Siliguri, phone in one hand, between customers in a bright shop or late evening at home. Glances first, reads only if the image and hook earn it. So: photo-led, big type, high contrast, one idea per slide.

## Two looks
- **Service (paper):** warm paper `#F2EDE4` with a faint 54px grid, ink `#12213F`. Calm, ledger-like.
- **News / CX Khabar (night):** `#0E1626` with a faint light grid, paper text. Feels like a trade bulletin. Alternating the two keeps the profile grid rhythmic.

## Colour (restrained, one signal)
Ink `#12213F` (logo navy) · Paper `#F2EDE4` · Night `#0E1626` · Signal `#E8622C` (container orange: accent words, numbers, step markers, CTA pill; about 10% of a slide) · Teal `#4BADA0` (logo; small dots only) · Light `#FBF8F3` (no pure white or black anywhere).

## Type
- **Anton**, uppercase: headlines and numbers (container-stencil feel). h1 112px, h2 84px, stat 300px.
- **Libre Caslon Text italic**: one or two emotional words per headline (`*word*`), the old trade-ledger voice.
- **Archivo**: body 29–36px; condensed (stretch 72%) uppercase for labels, header and footer bars, pills.

## Frame
Header bar (logo tile, CONTAINER XPRESS, route or CX KHABAR tag, `02/07`) and footer bar ("Save for later" or the CTA action, round arrow). Text stays 60px inside every edge.

## Slide kinds
`cover` (full-bleed photo, dark gradient, pills, hook) · `photo` (photo card + numbered callouts) · `steps` (numbered rows with thumbnails) · `stat` (giant number + unit + photo) · `grid` (1 large + 2 small photos) · `compare` (two honest columns, highlighted winner) · `timeline` (railway track, events as stations, `now` stop glows) · `checklist` (ruled tick boxes + verdict line) · `cta` (headline, optional chat mock, photo, action pill).

## Imagery
`assets/library.json`, by pillar and category. Real photos first; max 1 AI image per post; no reuse within 30 days; Indian or neutral scenes; no third-party logos as the subject.

## Bans
Flat text-only slides, gradient text, side-stripe accents, glass cards, hero-metric templates, identical icon cards, em dashes in copy, Inter / Instrument Serif / decorative monospace.
