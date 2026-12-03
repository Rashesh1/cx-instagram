#!/bin/zsh
# Make media/<id>/reel-upload.mp4 under 9.5 MB (browser upload limit is 10 MB) from the full-quality reel.
# 2-pass x264 at the largest bitrate that fits; audio copied untouched.
set -e
for id in "$@"; do
  src=media/$id/reel.mp4; out=media/$id/reel-upload.mp4; log=$(mktemp -d)/x264
  dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 $src)
  abr=$(ffprobe -v error -select_streams a -show_entries stream=bit_rate -of csv=p=0 $src)
  vbr=$(printf %.0f $(( (9.5 * 8 * 1048576 / dur - abr) * 0.97 )))
  common=(-c:v libx264 -preset slow -profile:v high -b:v $vbr -maxrate $((vbr * 2)) -bufsize $((vbr * 2))
          -pix_fmt yuv420p -color_range tv -colorspace bt709 -color_primaries bt709 -color_trc bt709 -passlogfile $log)
  ffmpeg -y -v error -i $src $common -pass 1 -an -f mp4 /dev/null
  ffmpeg -y -v error -i $src $common -pass 2 -c:a copy -movflags +faststart $out
  echo "$out $(( $(stat -f%z $out) / 1048576.0 )) MB, video $((vbr / 1000)) kbps"
done
