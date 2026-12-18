#!/usr/bin/env python3
"""從影片畫面 OCR 抽內嵌字幕：media/<名稱>/video.mp4
→ media/<名稱>/ocr.srt（校正頁會自動帶入參考欄）
前置：先跑 download_video.sh 下載 480p 影片；需安裝 tesseract-ocr + chi_tra
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CROP = "ih*0.78:ih*0.22:0:ih*0.78"   # 底部 22%（y 從 78% 起）
MIN_REPEAT = 2                       # 同字幕至少出現 N 個取樣點才採信


def fmt_ts(sec: float) -> str:
    h, m = divmod(int(sec), 3600)
    m, s = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d},000"


def ocr_frame(png: Path) -> str:
    r = subprocess.run(
        ["tesseract", str(png), "stdout", "-l", "chi_tra+eng", "--psm", "7"],
        capture_output=True, text=True)
    return re.sub(r"\s+", "", r.stdout).strip()


def probe_duration(video: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(video)],
        capture_output=True, text=True)
    return float(r.stdout.strip())


def main(name: str, fps: float) -> None:
    media = ROOT / "media" / name
    video = media / "video.mp4"
    if not video.exists():
        sys.exit(f"找不到 {video}，先跑 pipeline/download_video.sh {name}")
    dur = probe_duration(video)
    n = int(dur * fps)
    print(f"影片 {dur/60:.1f} 分，抽 {n} 張畫面 OCR…")

    seen: list[str] = []
    with tempfile.TemporaryDirectory() as td:
        png = Path(td) / "f.png"
        for k in range(n):
            t = k / fps
            subprocess.run([
                "ffmpeg", "-loglevel", "error", "-y",
                "-ss", f"{t:.2f}", "-i", str(video),
                "-frames:v", "1", "-vf", f"crop={CROP},scale=1280:-1", str(png),
            ], capture_output=True)
            seen.append(ocr_frame(png) if png.exists() else "")
            if (k + 1) % 60 == 0:
                print(f"  {k+1}/{n}")

    merged: list[tuple[float, float, str]] = []
    i = 0
    while i < len(seen):
        if not seen[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(seen) and seen[j + 1] == seen[i]:
            j += 1
        span = j - i + 1
        stable = (span >= MIN_REPEAT or
                  (i > 0 and seen[i - 1] == seen[i]) or
                  (j < len(seen) - 1 and seen[j + 1] == seen[i]))
        if stable:
            merged.append((i / fps, (j + 1) / fps, seen[i]))
        i = j + 1

    out = media / "ocr.srt"
    with open(out, "w", encoding="utf-8") as f:
        for k, (s, e, txt) in enumerate(merged, 1):
            f.write(f"{k}\n{fmt_ts(s)} --> {fmt_ts(min(e + 0.5, dur))}\n{txt}\n\n")
    print(f"OCR 完成：{len(merged)} 條字幕 → {out}")
    print("前 5 條預覽：")
    for s, _e, txt in merged[:5]:
        print(f"  [{s:6.1f}s] {txt}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("用法: ocr_subs.py <名稱> [每秒取樣數=1]")
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 1.0)
