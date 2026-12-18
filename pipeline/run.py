#!/usr/bin/env python3
"""總指揮：inbox/<檔名> → 完整管線到校正頁

用法:
  venv/bin/python pipeline/run.py              # 列出 inbox 待處理影片
  venv/bin/python pipeline/run.py <檔名>       # 處理 inbox/<檔名>（跑完整管線＋開校正頁）

流程: 抽音訊16k → VAD切句 → (有tesseract就OCR內嵌字幕) → 草稿ASR → 校正頁
校正頁: http://127.0.0.1:5001
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PIPE = ROOT / "pipeline"
INBOX = ROOT / "inbox"
EXTS = {".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4a", ".mp3", ".wav", ".opus", ".flac"}


def run(cmd: list[object]) -> None:
    print(f"\n$ {' '.join(str(c) for c in cmd)}")
    r = subprocess.run([str(c) for c in cmd], cwd=ROOT)
    if r.returncode != 0:
        sys.exit(f"✗ 步驟失敗：{' '.join(str(c) for c in cmd)}")


def probe_duration(video: Path) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(video)], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def tesseract_ok() -> bool:
    return shutil.which("tesseract") is not None


def main() -> None:
    INBOX.mkdir(exist_ok=True)
    files = sorted(f for f in INBOX.iterdir()
                   if f.suffix.lower() in EXTS and not f.name.startswith("."))
    if len(sys.argv) < 2:
        if not files:
            print(f"inbox/ 目前沒有影片。把影片丟進 {INBOX}/ 後執行：")
            print(f"  venv/bin/python pipeline/run.py <檔名>")
        else:
            print("inbox/ 待處理：")
            for f in files:
                d = probe_duration(f)
                extra = f"（{d/60:.1f} 分）" if d else ""
                ocr = "＋OCR可用" if tesseract_ok() else "（無OCR，人工校正）"
                print(f"  {f.name} {extra} {ocr}")
            print(f"\n開始處理：venv/bin/python pipeline/run.py {files[0].name}")
        return

    src = INBOX / sys.argv[1]
    if not src.exists():
        sys.exit(f"找不到 {src}")
    name = src.stem

    # 步驟 1：抽音訊 16k mono wav
    media = ROOT / "media" / name
    media.mkdir(parents=True, exist_ok=True)
    wav = media / "audio.wav"
    if not wav.exists():
        print(f"[1/5] 抽音訊 → {wav.name}")
        run(["ffmpeg", "-loglevel", "error", "-y", "-i", src,
             "-vn", "-ac", "1", "-ar", "16000", wav])
    else:
        print(f"[1/5] 音訊已存在，跳過")

    # 步驟 2：VAD 切句
    if not (ROOT / "segments" / name / "segments.tsv").exists():
        print("[2/5] VAD 切句")
        run([ROOT / "venv/bin/python", PIPE / "prepare.py", name])

    # 步驟 3：OCR 內嵌字幕（有裝 tesseract 才做）
    if tesseract_ok() and not (media / "ocr.srt").exists():
        dur = probe_duration(src)
        if dur > 0:  # 有影像軌才 OCR
            print("[3/5] OCR 內嵌字幕（含 480p 影片轉檔）")
            mp4 = media / "video.mp4"
            if not mp4.exists():
                run(["ffmpeg", "-loglevel", "error", "-y", "-i", src,
                     "-vf", "scale=-2:480", "-c:v", "libx264", "-preset", "fast",
                     "-an", mp4])
            run([ROOT / "venv/bin/python", PIPE / "ocr_subs.py", name])
        else:
            print("[3/5] 純音訊檔，跳過 OCR")
    else:
        print("[3/5] OCR 略過（未裝 tesseract 或已完成）")

    # 步驟 4：草稿 ASR
    if not (ROOT / "drafts" / name / "draft.json").exists():
        print("[4/5] 草稿 ASR（CPU，可能數十分鐘）")
        run([ROOT / "venv/bin/python", PIPE / "draft_asr.py", name])

    # 步驟 5：校正頁
    print("[5/5] 啟動校正頁")
    run([ROOT / "venv/bin/python", PIPE / "correct_app.py", name, "5001"])


if __name__ == "__main__":
    main()
