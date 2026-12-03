#!/bin/zsh
# Daily (launchd, 14:00 IST, after Gemini's free quota resets at midnight Pacific):
# render reels for approved, voiced posts whose reel is missing or older than the post file.
# Upcoming posts go first. Voice lines are cached, so a run cut short by the quota resumes free next day.
export PATH="/opt/homebrew/bin:/usr/bin:/bin"
cd "${0:A:h}/.." || exit 1
today=$(date +%F)
pending=()
for f in content/queue/*.json(N); do
  id=${f:t:r}
  .venv/bin/python -c "import json,sys;p=json.load(open('$f'));sys.exit(0 if p.get('status')=='approved' and any(s.get('voice') or s.get('say') for s in p['slides']) else 1)" || continue
  [[ -f media/$id/reel.mp4 && media/$id/reel.mp4 -nt $f ]] && continue
  pending+=$id
done
# upcoming dates first (ids start with YYYY-MM-DD), then past ones
up=(); past=()
for id in ${(o)pending}; do [[ ${id[1,10]} > $today || ${id[1,10]} == $today ]] && up+=$id || past+=$id; done
done_ids=(); failed=()
for id in $up $past; do
  echo "$(date '+%F %T') render $id"
  [[ -n $DRY ]] && continue
  if .venv/bin/python -m cxig reel $id && zsh scripts/upload-copy.sh $id; then done_ids+=$id; else failed+=$id; fi
done
msg="Reels ready: ${#done_ids} (${(j:, :)done_ids}). Waiting on quota: ${#failed}."
echo "$(date '+%F %T') $msg"
(( ${#pending} )) && osascript -e "display notification \"$msg\" with title \"CX reels\""
exit 0
