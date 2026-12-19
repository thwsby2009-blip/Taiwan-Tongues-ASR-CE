#!/usr/bin/env python3
"""校正頁：drafts/<name>/draft.json → 人工校正 → 匯出 train.tsv
用法: venv/bin/python pipeline/correct_app.py <名稱> [port]
若 media/<name>/ 有 .srt 官方字幕，會自動帶入「參考」欄供確認。
"""
import json
import re
import sys
from pathlib import Path

from flask import Flask, jsonify, request, send_file

ROOT = Path(__file__).resolve().parent.parent
NAME = sys.argv[1] if len(sys.argv) > 1 else sys.exit("用法: correct_app.py <名稱> [port]")
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 5001
SEG_DIR = ROOT / "segments" / NAME
DRAFT = ROOT / "drafts" / NAME / "draft.json"

app = Flask(NAME)


def load_srt_cues() -> list[tuple[float, float, str]]:
    cues = []
    for srt in sorted((ROOT / "media" / NAME).glob("*.srt")):
        text = srt.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(
            r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->.*?\n(.*?)(?=\n\n|\n\d+:|$)",
            text, re.S,
        ):
            h, mi, s, ms = (int(x) for x in m.groups()[:4])
            body = re.sub(r"<[^>]+>", "", m.group(5)).strip().replace("\n", " ")
            if body:
                cues.append((h * 3600 + mi * 60 + s + ms / 1000, 0.0, body))
    # 結束時間 = 下一條開始（簡化，足供帶入用）
    return [(c[0], cues[i + 1][0] if i + 1 < len(cues) else c[0] + 5, c[2])
            for i, c in enumerate(cues)]


def rows() -> list[dict]:
    data = json.load(open(DRAFT, encoding="utf-8"))
    cues = load_srt_cues()
    for r in data:
        if not r.get("ref"):
            seg_s, seg_e = r["start"], r["end"]
            hits = [c[2] for c in cues
                    if c[0] < seg_e and c[1] > seg_s + (seg_e - seg_s) * 0.3]
            if hits:
                r["ref"] = " ".join(hits)
                r["ref_source"] = "srt"
    return data


HTML = """<!doctype html><html lang="tw"><head><meta charset="utf-8">
<title>台語語料校正 — {{name}}</title><style>
body{font-family:system-ui;max-width:860px;margin:24px auto;padding:0 12px;color:#222}
.bar{position:sticky;top:0;background:#fff;padding:10px 0;border-bottom:2px solid #ddd;z-index:5}
button{padding:8px 18px;font-size:15px;cursor:pointer}
.seg{border:1px solid #ddd;border-radius:8px;padding:10px 12px;margin:10px 0}
.seg.skip{opacity:.4;background:#f6f6f6}
.meta{color:#777;font-size:12px} audio{width:100%;height:32px}
textarea{width:100%;box-sizing:border-box;font-size:16px;padding:6px;margin-top:6px;
  border:1px solid #bbb;border-radius:4px}
.ref{background:#f0f7ff;border-color:#7ab} .srttag{color:#1a6;font-size:11px}
label{font-size:13px;cursor:pointer} .done{color:#1a7;font-weight:bold}
</style></head><body>
<div class="bar"><b>{{name}}</b>　{{count}} 段
 <button onclick="saveAll()">儲存全部</button><span id="msg"></span>
 <a href="/export" onclick="return confirm('先儲存了嗎？')"><button>匯出 train.tsv</button></a>
</div>
{% for r in rows %}
<div class="seg {{'skip' if r.skip}}" id="seg{{r.id}}">
 <div class="meta">#{{r.id}}　{{'%d:%04.1f'|format(r.start//60, r.start%60)}}–{{'%d:%04.1f'|format(r.end//60, r.end%60)}}
  {% if r.get('ref_source')=='srt' %}<span class="srttag">字幕帶入</span>{% endif %}
  <label style="float:right"><input type="checkbox" class="sk" {{'checked' if r.skip}}
   onchange="this.closest('.seg').classList.toggle('skip',this.checked)"> 略過</label></div>
 <audio controls preload="none" src="/audio/{{r.file}}"></audio>
 <textarea rows="2" class="tx" data-id="{{r.id}}" placeholder="校正後的台語…">{{r.ref or r.draft}}</textarea>
 <div class="meta">草稿：{{r.draft or '（空）'}}</div>
</div>
{% endfor %}
<script>
async function saveAll(){
 const rows=[...document.querySelectorAll('.tx')].map(t=>({
   id:+t.dataset.id, ref:t.value.trim(),
   skip:t.closest('.seg').querySelector('.sk').checked}));
 const r=await fetch('/save',{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify(rows)});
 document.getElementById('msg').textContent = r.ok?' ✓已存 '+new Date().toLocaleTimeString():' ✗失敗';
}
setInterval(()=>{document.querySelectorAll('audio').forEach(a=>a.pause())}, 50);
</script></body></html>"""


@app.get("/")
def index():
    return HTML.replace("{{name}}", NAME).replace("{{count}}", str(len(rows())))


@app.get("/audio/<path:fn>")
def audio(fn):
    return send_file(SEG_DIR / fn, mimetype="audio/wav")


@app.post("/save")
def save():
    updates = {u["id"]: u for u in request.get_json()}
    data = rows()
    for r in data:
        u = updates.get(r["id"])
        if u:
            r["ref"], r["skip"] = u["ref"], bool(u["skip"])
    json.dump(data, open(DRAFT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return jsonify(ok=True, saved=len(updates))


@app.get("/export")
def export():
    data = rows()
    out_dir = ROOT / "corpus_out" / NAME
    out_dir.mkdir(parents=True, exist_ok=True)
    # 來源優先序：人工校正 ref > gemini 聽寫 > ASR 草稿（避免 OCR 亂碼蓋掉 gemini 成品）
    gem = {}
    gem_path = ROOT / "drafts" / NAME / "gemini_transcript.json"
    if gem_path.exists():
        try:
            g = json.load(open(gem_path, encoding="utf-8"))
            gem = {k: v.get("text", "") for k, v in g.items() if v.get("ok")}
        except Exception:
            gem = {}
    kept = []
    for r in data:
        if r["skip"]:
            continue
        # 人工 ref（非 srt 自動帶入）> gemini 聽寫 > ASR 草稿；OCR 自動 ref 一律不採
        human_ref = r.get("ref") if (r.get("ref") and r.get("ref_source") != "srt") else None
        text = (human_ref or gem.get(str(r["id"]), "") or r["draft"]).strip()
        if text:
            kept.append((r, text))
    with open(out_dir / "train.tsv", "w", encoding="utf-8") as f:
        f.write("path\tsentence\n")
        for r, text in kept:
            f.write(f"segments/{NAME}/{r['file']}\t{text}\n")
    n_ref = sum(1 for r, t in kept if r.get("ref") and r.get("ref_source") != "srt")
    n_gem = sum(1 for r, t in kept if not (r.get("ref") and r.get("ref_source") != "srt") and gem.get(str(r["id"]), ""))
    return f"匯出 {len(kept)}/{len(data)} 段（人工 {n_ref}＋gemini {n_gem}＋ASR草稿 {len(kept)-n_ref-n_gem}）→ {out_dir/'train.tsv'}"


if __name__ == "__main__":
    if not DRAFT.exists():
        sys.exit(f"找不到 {DRAFT}，先跑 pipeline/draft_asr.py {NAME}")
    print(f"校正頁：http://127.0.0.1:{PORT}  （Ctrl+C 結束）")
    app.run(host="0.0.0.0", port=PORT, debug=False)
