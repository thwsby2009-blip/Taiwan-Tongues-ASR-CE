#!/usr/bin/env python3
"""把指定段重置為未完成（ok=false、清空 text），讓 gemini_transcribe 重聽。

用法：venv/bin/python pipeline/reset_segments.py <名稱> <seg_id> [<seg_id> ...]
自動先備份 gemini_transcript.json（.bak-時間戳）。
"""
import json
import os
import shutil
import sys
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    name, seg_ids = sys.argv[1], sys.argv[2:]
    path = os.path.join(BASE, "drafts", name, "gemini_transcript.json")
    bak = f"{path}.bak-{time.strftime('%Y%m%d-%H%M%S')}"
    shutil.copy2(path, bak)
    data = json.load(open(path, encoding="utf-8"))
    for sid in seg_ids:
        if sid in data:
            data[sid] = {"text": "", "model": None, "ok": False, "err": "manual reset for re-transcribe"}
            print(f"reset seg_{sid}")
        else:
            print(f"seg_{sid} 不存在，略過")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
    print(f"backup → {bak}")

if __name__ == "__main__":
    main()
