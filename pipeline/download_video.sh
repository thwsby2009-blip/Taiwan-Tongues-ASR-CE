#!/usr/bin/env bash
# 下載 480p 影片（供 OCR 內嵌字幕用）
# 用法: ./pipeline/download_video.sh <YouTube網址> [名稱]
set -euo pipefail
cd "$(dirname "$0")/.."

URL="${1:?用法: download_video.sh <YouTube網址> [名稱]}"
NAME="${2:?用法: download_video.sh <網址> <名稱>}"
DEST="media/$NAME"
mkdir -p "$DEST"

yt-dlp -f 'bv*[height<=480]+ba/b[height<=480]' \
  --merge-output-format mp4 --no-playlist \
  -o "$DEST/video.%(ext)s" "$URL"
ls -lh "$DEST"
