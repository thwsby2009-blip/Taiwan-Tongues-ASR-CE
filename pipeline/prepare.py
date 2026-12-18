#!/usr/bin/env python3
"""VAD 切句：media/<name>/audio.wav → segments/<name>/seg_XXXX.wav + segments.tsv"""
import csv
import sys
from pathlib import Path

import numpy as np
from faster_whisper.audio import decode_audio
from faster_whisper.vad import VadOptions, get_speech_timestamps

SR = 16000
MIN_DUR = 0.8      # 秒，過短丟棄
MAX_DUR = 28.0     # 秒，超長硬切（Whisper 上限 30s）
PAD = 0.15         # 兩端留白秒數
GAP_MERGE = 0.4    # 間隔小於此秒數直接合併


def main(name: str) -> None:
    root = Path(__file__).resolve().parent.parent
    audio_path = root / "media" / name / "audio.wav"
    if not audio_path.exists():
        sys.exit(f"找不到 {audio_path}，先跑 pipeline/download.sh")
    out_dir = root / "segments" / name
    out_dir.mkdir(parents=True, exist_ok=True)

    audio = decode_audio(str(audio_path), sampling_rate=SR)
    opts = VadOptions(
        min_speech_duration_ms=400,
        min_silence_duration_ms=350,
        speech_pad_ms=int(PAD * 1000),
    )
    ts = get_speech_timestamps(audio, opts)

    # 轉秒：faster-whisper 回傳樣本索引；若數值超過音訊總秒數則必為樣本，否則視為秒
    max_end = max(t["end"] for t in ts) if ts else 0
    dur = len(audio) / SR
    if max_end > dur:
        spans = [(t["start"] / SR, t["end"] / SR) for t in ts]
    else:
        spans = [(float(t["start"]), float(t["end"])) for t in ts]

    # 合併近距離段落
    merged: list[list[float]] = []
    for s, e in spans:
        if merged and s - merged[-1][1] < GAP_MERGE:
            merged[-1][1] = e
        else:
            merged.append([s, e])

    # 留白、裁短、超長硬切
    cuts: list[tuple[float, float]] = []
    for s, e in merged:
        s = max(0.0, s - PAD)
        e = min(len(audio) / SR, e + PAD)
        if e - s < MIN_DUR:
            continue
        pos = s
        while e - pos > MAX_DUR:
            cuts.append((pos, pos + MAX_DUR))
            pos += MAX_DUR
        cuts.append((pos, e))

    tsv_path = out_dir / "segments.tsv"
    with open(tsv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter="\t")
        w.writerow(["id", "file", "start", "end"])
        total = 0.0
        for i, (s, e) in enumerate(cuts):
            fname = f"seg_{i:04d}.wav"
            cmd = [
                "ffmpeg", "-loglevel", "error", "-y",
                "-ss", f"{s:.3f}", "-t", f"{e - s:.3f}",
                "-i", str(audio_path),
                "-ac", "1", "-ar", str(SR), str(out_dir / fname),
            ]
            subprocess_ok = _run(cmd)
            if not subprocess_ok:
                print(f"  跳過 {fname}（ffmpeg 失敗）")
                continue
            w.writerow([i, fname, f"{s:.2f}", f"{e:.2f}"])
            total += e - s
    n = len(cuts)
    print(f"{name}: {n} 個段落，語音共 {total/60:.1f} 分鐘 → {tsv_path}")


def _run(cmd: list[str]) -> bool:
    import subprocess
    return subprocess.run(cmd).returncode == 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("用法: prepare.py <名稱>")
    main(sys.argv[1])
