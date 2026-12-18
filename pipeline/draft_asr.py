#!/usr/bin/env python3
"""跑草稿逐字稿：segments/<name>/ → drafts/<name>/draft.json
解碼參數依 issue #25 教訓：關前文提示、關時間戳（避免重複迴圈）。
"""
import argparse
import csv
import json
import time
from pathlib import Path

from faster_whisper import WhisperModel


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--lang", default="zh", help="Whisper 語系代碼（nan 不被接受，台語用 zh）")
    ap.add_argument("--beam", type=int, default=5)
    args = ap.parse_args()

    root = Path(__file__).resolve().parent.parent
    seg_dir = root / "segments" / args.name
    seg_tsv = seg_dir / "segments.tsv"
    if not seg_tsv.exists():
        raise SystemExit(f"找不到 {seg_tsv}，先跑 pipeline/prepare.py")

    rows = list(csv.DictReader(open(seg_tsv, encoding="utf-8"), delimiter="\t"))
    model_dir = root / "models" / "zhtw"
    if not model_dir.exists():
        raise SystemExit(f"找不到模型 {model_dir}，先下載 adi-gov-tw/Taiwan-Tongues-ASR-CE-v1.0")

    print(f"載入模型（CPU int8）…")
    model = WhisperModel(str(model_dir), device="cpu", compute_type="int8", cpu_threads=8)

    out_dir = root / "drafts" / args.name
    out_dir.mkdir(parents=True, exist_ok=True)
    out_rows = []
    t0 = time.time()
    for i, r in enumerate(rows):
        wav = str(seg_dir / r["file"])
        segments, _info = model.transcribe(
            wav,
            language=args.lang,
            beam_size=args.beam,
            condition_on_previous_text=False,
            without_timestamps=True,
            vad_filter=False,
        )
        text = "".join(s.text for s in segments).strip()
        out_rows.append({
            "id": int(r["id"]), "file": r["file"],
            "start": float(r["start"]), "end": float(r["end"]),
            "draft": text, "ref": "", "skip": not text,
        })
        print(f"[{i+1}/{len(rows)}] {r['file']} {text[:40]}")

    json.dump(out_rows, open(out_dir / "draft.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    dt = time.time() - t0
    total_audio = sum(float(r["end"]) - float(r["start"]) for r in rows)
    print(f"完成 {len(rows)} 段 / 音訊 {total_audio/60:.1f} 分 / 耗時 {dt/60:.1f} 分"
          f"（速度 {total_audio/dt:.2f}x 即時）→ {out_dir/'draft.json'}")


if __name__ == "__main__":
    main()
