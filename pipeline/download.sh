#!/usr/bin/env bash
# 下載台語影片：音訊(16k mono wav) + 官方字幕 + metadata
# 用法: ./pipeline/download.sh <YouTube網址> [名稱]
set -euo pipefail
cd "$(dirname "$0")/.."

URL="${1:?用法: download.sh <YouTube網址> [名稱]}"
NAME="${2:-$(date +%Y%m%d_%H%M%S)}"
DEST="media/$NAME"
mkdir -p "$DEST"

yt-dlp \
  -f 'bestaudio[abr<=160]/bestaudio' \
  --extract-audio --audio-format wav \
  --postprocessor-args 'ffmpeg:-ac 1 -ar 16000' \
  --write-subs --write-auto-subs --sub-langs 'zh.*,nan.*' --convert-subs srt \
  --write-info-json \
  -o "$DEST/audio.%(ext)s" \
  --no-playlist \
  "$URL"

echo "--- 完成，產出："
ls -lh "$DEST"
