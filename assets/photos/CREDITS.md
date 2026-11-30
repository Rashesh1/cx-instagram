# Photo library

`assets/library.json` lists every photo: id, pillar (service/news), category, description, source, ai flag.

- `service/cx-site/`: Container Express website images. Mostly AI-generated (ai: true), so max 1 per post. Committed.
- Everything else: Pexels (free license), source id in library.json (pexels.com/photo/<id>). Kept local, not committed.
- Real CX photos from the owner go in `service/real/` (add to library.json with ai: false). They beat everything else.
