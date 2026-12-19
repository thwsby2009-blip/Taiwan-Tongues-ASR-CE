#!/usr/bin/env python3
"""用 Gemini 聽寫 segments/*.wav 成台語逐字稿（比 ASR 草稿/純文字校正強）。

用法：venv/bin/python pipeline/gemini_transcribe.py <名稱> [--model gemini-3.7-flash]
輸出：drafts/<名稱>/gemini_transcript.json
  {"<seg_id>": {"text": "...", "model": "...", "ok": true/false, "err": "..."} , ...}
每段完成立即寫入（可斷點續跑）；重跑時已 ok 的段自動跳過。
"""
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY_PATH = os.path.expanduser("~/.ssh/tai-gemini.key")
KEY = open(KEY_PATH).read().strip() if os.path.exists(KEY_PATH) else ""
SYSTEM = (
    "你是台語聽打員。規則：逐字完整轉寫音訊為台語漢字（教育部台灣台語推薦用字），"
    "保持口語、含語尾詞與重複詞，不翻成華語、不省略、不摘要。"
    "28 秒的音訊通常有 100–160 字。只輸出轉寫文字本身。"
)

def call(model, wav_b64, timeout=180):
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM}]},
        "contents": [{"role": "user", "parts": [
            {"inline_data": {"mime_type": "audio/wav", "data": wav_b64}},
            {"text": "完整逐字轉寫這段音訊。"},
        ]}],
        "generationConfig": {"temperature": 0.1, "maxOutputTokens": 2000},
    }
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={KEY}",
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        out = json.load(resp)
    cands = out.get("candidates", [])
    if not cands:
        return "", f"no candidates: {json.dumps(out, ensure_ascii=False)[:150]}"
    parts = cands[0].get("content", {}).get("parts", [])
    text = "".join(p.get("text", "") for p in parts).strip()
    if not text:
        return "", f"empty text: finishReason={cands[0].get('finishReason')}"
    return text, None

def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    name = sys.argv[1]
    model = "gemini-3.7-flash"
    if "--model" in sys.argv:
        model = sys.argv[sys.argv.index("--model") + 1]

    seg_dir = os.path.join(BASE, "segments", name)
    out_path = os.path.join(BASE, "drafts", name, "gemini_transcript.json")
    segs_tsv = os.path.join(seg_dir, "segments.tsv")
    if not os.path.exists(segs_tsv):
        sys.exit(f"找不到 {segs_tsv}")
    rows = []
    with open(segs_tsv, encoding="utf-8") as f:
        header = f.readline().rstrip("\n\r").split("\t")
        for line in f:
            if line.strip():
                rows.append(dict(zip(header, line.rstrip("\n\r").split("\t"))))

    results = {}
    if os.path.exists(out_path):
        with open(out_path, encoding="utf-8") as f:
            results = json.load(f)

    t0 = time.time()
    for i, row in enumerate(rows):
        sid = row["id"]
        if results.get(sid, {}).get("ok"):
            continue  # 續跑：已完成就跳過
        wav_path = os.path.join(seg_dir, row["file"])
        wav = open(wav_path, "rb").read()
        b64 = base64.b64encode(wav).decode()
        text, err = None, None
        for attempt in range(2):
            try:
                text, err = call(model, b64)
                if text:
                    break
            except urllib.error.HTTPError as e:
                err = f"HTTP {e.code}: {e.read()[:120].decode(errors='replace')}"
            except Exception as e:
                err = str(e)[:200]
            time.sleep(20)
        results[sid] = {"text": text or "", "model": model if text else None,
                        "ok": bool(text), "err": err}
        # 每段立即落地（可續跑）
        tmp = out_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=1)
        os.replace(tmp, out_path)
        done = sum(1 for v in results.values() if v.get("ok"))
        print(f"[{i+1}/{len(rows)}] seg_{sid} {'ok' if text else 'FAIL: ' + str(err)[:80]}", flush=True)

    ok = sum(1 for v in results.values() if v.get("ok"))
    print(f"完成 {ok}/{len(rows)} 段，耗時 {(time.time()-t0)/60:.1f} 分 → {out_path}", flush=True)

if __name__ == "__main__":
    main()
