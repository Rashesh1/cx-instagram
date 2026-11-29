# CX Instagram Engine — Design (2026-11-29)

## Goal
Free, automated Instagram page for Container Express that posts one carousel or reel daily, educating tile/marble dealers (N. Bengal, Bihar, Assam) that rail freight exists for tiles, plus add-on light cargo (sanitaryware, cartons, disposable cutlery, light goods) loaded on top of tile containers. Cost: Rs 0.

## Decisions (user-approved)
- Account: Instagram Business, ready. Needs linked Facebook Page for Graph API.
- Language: Hinglish (Roman script). Reels: faceless, animated text + free TTS voiceover.
- Content: Phase 1 Claude writes monthly batch, user approves via WhatsApp (Kapso). Later autonomous.
- Infra: GitHub Actions cron (no server). Oracle VM only as fallback.
- Publishing: official Instagram Graph API. No follow/like/comment automation (ban risk).

## Architecture
1. brand/TASTE.md : voice, tokens (navy #1B2F5B, teal #4BADA0, cream #F7F4EF), liked hooks, reference posts, banned claims. Updated from every rejection.
2. content/queue/*.json : one post per file {id, type carousel|reel, topic, slides/script, caption, hashtags, status draft|approved|published, publish_date}.
3. Writer : Phase 1 = Claude batch. Phase 2 = free-LLM router (FreeLLMAPI-style failover over Gemini/Groq/Cerebras/OpenRouter) fed by intel brief + content calendar.
4. Guard : rule checker rejects rates/prices, fixed delivery dates, unsupported claims, wrong spelling of brand.
5. Renderer : carousel = HTML template -> Playwright PNG (reuse website/carousels template). Reel = edge-tts + ffmpeg/animated frames.
6. Approval : renderer sends preview to user WhatsApp via Kapso; YES/NO updates status.
7. Publisher : GitHub Action daily, publishes approved post via Graph API (media hosted via raw GitHub / release URL). Weekly token refresh job (60-day token). Failure -> WhatsApp alert.
8. Autonomy ramp : P1 all approved -> P2 auto-publish with 12h veto -> P3 autonomous, guard + weekly spot-check.

## Constraints
- Never quote rates; delivery as windows; no RERA-style unsupported claims; add-on cargo framed as "space on top of tile load", subject to enquiry.
- Free tiers change and may train on prompts: only public marketing content goes to them.
- Meta limits: 50 posts/24h; carousel up to 10 slides.

## Open items
- Reference reels/carousels from user; confirm Facebook Page link; Kapso WhatsApp 24h window needs template or user reply to open.
- Verify Meta app review not needed for own account (test in dev mode).

## Phases
1. Foundations: repo, TASTE.md, carousel renderer, 5 sample posts.
2. Publisher + token refresh + one live test post.
3. Reel renderer (Hinglish TTS).
4. Approval via WhatsApp + daily schedule.
5. Intel-fed autonomous writer + autonomy ramp.
