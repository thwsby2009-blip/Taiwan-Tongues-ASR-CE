#!/usr/bin/env python3
"""把 gemini_transcript.json 匯出成 train.tsv（格式同 sample_corpus）＋ 回填 ChatGPT 整合表 I 欄。

用法：venv/bin/python pipeline/export_gemini_tsv.py <名稱> [xlsx路徑]
產出：
  corpus_out/<名稱>/train.tsv          path\tsentence（gemini 聽寫 v0）
  drafts/<名稱>/model_map.json         每段聽寫用的模型（供日後升級重跑）
  整合表 I 欄                          gemini 聽寫文字（校正狀態維持「未校正」＝未經人工聆聽確認）
"""
import json
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    name = sys.argv[1]
    gt_path = os.path.join(BASE, "drafts", name, "gemini_transcript.json")
    dr_path = os.path.join(BASE, "drafts", name, "draft.json")
    gt = json.load(open(gt_path, encoding="utf-8"))
    dr = json.load(open(dr_path, encoding="utf-8"))

    out_dir = os.path.join(BASE, "corpus_out", name)
    os.makedirs(out_dir, exist_ok=True)
    tsv_path = os.path.join(out_dir, "train.tsv")
    lines, model_map = [], {}
    for d in sorted(dr, key=lambda x: x["id"]):
        sid = str(d["id"])
        v = gt.get(sid, {})
        text = (v.get("text") or "").strip().replace("\t", " ").replace("\n", " ")
        if not text:
            print(f"警告: seg_{sid} 無文字，跳過")
            continue
        lines.append(f"segments/{name}/{d['file']}\t{text}")
        model_map[sid] = v.get("model")
    with open(tsv_path, "w", encoding="utf-8") as f:
        f.write("path\tsentence\n" + "\n".join(lines) + "\n")
    with open(os.path.join(BASE, "drafts", name, "model_map.json"), "w", encoding="utf-8") as f:
        json.dump(model_map, f, ensure_ascii=False, indent=1)
    print(f"train.tsv: {len(lines)} 段 → {tsv_path}")

    if len(sys.argv) > 2:
        import openpyxl
        xlsx = sys.argv[2]
        wb = openpyxl.load_workbook(xlsx)
        ws = wb["54段校正整合"]
        filled = 0
        for row in ws.iter_rows(min_row=2):
            sid = str(row[0].value)
            v = gt.get(sid, {})
            if v.get("ok") and v.get("text"):
                row[8].value = v["text"].strip()  # I 欄：台語人工校正稿（機器初稿）
                filled += 1
        wb.save(xlsx)
        print(f"整合表 I 欄回填 {filled} 段（校正狀態維持未校正＝未經人工聆聽確認）→ {xlsx}")

if __name__ == "__main__":
    main()
