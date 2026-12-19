#!/usr/bin/env python3
"""掃 train.tsv（或 gemini_transcript.json）中的拉丁字母/外語雜訊段。

用法：venv/bin/python pipeline/scan_latin.py <名稱>
"""
import json
import os
import re
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def main():
    name = sys.argv[1]
    gt = json.load(open(os.path.join(BASE, "drafts", name, "gemini_transcript.json"), encoding="utf-8"))
    dirty = []
    for k, v in sorted(gt.items(), key=lambda x: int(x[0])):
        t = v.get("text", "")
        if not v.get("ok") or not t:
            continue
        latin = re.findall(r"[A-Za-zāēīōūáéíóúàèìòùâêîôûā̆ē̆ĭō̆ŏ]+", t)
        # 台語文本允許少量拉丁（如 FB、DNA），抓「長串或含聲調符」的羅馬字殘留
        susp = [w for w in latin if len(w) > 2 or any(c in w for c in "āēīōūáéíóú")]
        interj = [w for w in ("Wait", "YES", "OK", "Hmm", "oh no") if w in t]
        if susp or interj:
            dirty.append((k, susp[:5], interj, t[:60]))
    print(f"拉丁雜訊段: {len(dirty)}")
    for k, susp, interj, head in dirty:
        print(f"  [{k}] {susp} {interj} | {head}")

if __name__ == "__main__":
    sys.exit(main())
