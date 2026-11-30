# CX content engine: design (approved 2026-11-30)

Goal: an Instagram + Facebook presence that makes Container Express **the page tile dealers follow for trade and transport knowledge**. Authority first; leads follow from trust.

Decisions (owner): authority-first · audience = dealers + Morbi trade · 5 posts/week · carousels now, reels as the goal · same content on Instagram and Facebook · soft background music on every post.

## 1. Knowledge map (what we research)

| Ring | Track | Example angle |
|---|---|---|
| 1 Our service | sealed container, rake, e-way bill, planned delivery, light goods with tiles, RR/LR/GST, transit windows | "Day 1 to day 12 of your container" |
| 2 Goods & origin | Morbi ceramics (fuel, prices, capacity, plants, shutdowns, BIS, exports), sanitaryware, other Morbi goods | "Morbi fuel crisis: start, peak, now" |
| 3 Demand | construction/housing in NE + Bihar, festival peaks (Durga Puja, Chhath, Bihu) | "Why tile demand spikes before Chhath" |
| 4 Transport economics | diesel, truck rates/availability, strikes, tolls, rail freight policy, Gati Shakti, DFC, NE rail, Siliguri corridor | "Truck crisis: what dealers did" |
| 5 Disruptions | monsoon, floods, landslides, NH closures, rake shortages | "Plan June to Sept orders" |
| 6 Rules & money | GST, e-way bill rules, credit practice, transit insurance | "E-way bill expired mid-route?" |
| 7 Region | Siliguri, Guwahati, Patna markets, Nepal/Bhutan/Bangladesh trade via Siliguri | city spotlight |

Lives in `research/MAP.md` with sources per ring (official first: PIB, Railway Board/NFR, CBIC/GST, e-way bill portal, IMD, Gujarat Gas, Morbi Ceramic Association; then trade press; then regional; then Google News queries).

## 2. Fact bank

`research/facts.jsonl`, one fact per line: `id, ring, claim, date, sources[], confidence (confirmed|reported), angle, added, expires`. Rules: **confirmed** = official or two independent outlets, may carry numbers; **reported** = one outlet, must say "reportedly"; rumours never stored. Conflicting figures are stored as a range with both sources, or dropped. Evergreen facts (`expires: null`) feed explainers. Old stories are revisited as **reports** (start, peak, now), not re-announced.

## 3. Content playbook

Formats: report/timeline (dark) · explainer (paper) · fit check (paper) · myth vs fact (paper) · journey (paper) · number of the week (dark) · city spotlight (paper).

Week: Mon report/news (dark) · Tue explainer · Wed fit check or myth · Thu number/short news (dark) · Fri journey or city spotlight (only direct service post).

Hook (slide 1): ≤8 words, Hinglish, dealer words; types stakes / curiosity gap / number / myth flip / self-identify; never promise what slides don't deliver. Flow: hook → context → 3-5 one-idea slides → "aapke liye matlab" → CTA. CTA ladder (one per post): save, share, follow, comment question, WhatsApp (Fri only). Caption: hook first line, 3-5 short lines, closing question, 5-8 hashtags. Weekly learning loop: saves/shares/reach per format into TASTE.md lessons log.

## 4. Formats and channels

- Every post is written once and rendered as a **carousel** and (from the reel build on) a **reel**: same photos with slow pan/zoom, word-by-word captions, Hinglish TTS voiceover, soft music. Mix tilts to reels once they beat carousels in insights.
- **Music**: business accounts can't use most trending songs, and the API can't attach Instagram music. Weekly pack suggests business-safe trending audio per post (owner adds in-app, ~10 s); automated reels carry royalty-free music mixed in.
- **Facebook Page** "Container xpress": same content; API auto-posting (not blocked by the Instagram flag). Instagram manual until the "established presence" flag clears, then auto.

## 5. Where things run

| Part | Runs on |
|---|---|
| Nightly news sweep (RSS, Google News, official notices) → candidate facts | Oracle server (free) |
| First drafts, summaries | Oracle + free models (Gemini/Groq) |
| Fact verification, topic choice, final writing, taste | Claude, one scheduled session/week |
| Render carousels + reels | Oracle |
| Post to Facebook | Oracle (auto) |
| Post to Instagram | owner in-app until flag clears, then auto |

Owner time: ~15-20 min/week (approve Sunday pack on WhatsApp, schedule IG posts with music).

## Build order
1. Knowledge map + fact bank. 2. Timeline, checklist, myth templates + Morbi fuel-crisis report. 3. Reel renderer. 4. Weekly writer + pack. 5. Facebook auto-post. 6. Instagram auto-post after flag clears.

## Out of scope now
Paid tools, AI avatar presenters, comment-keyword DM automation, ads.
