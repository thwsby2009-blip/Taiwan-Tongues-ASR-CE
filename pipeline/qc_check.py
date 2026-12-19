#!/usr/bin/env python3
"""體檢 gemini_transcript.json：字數/時長合理性、拒答樣式、模型來源標記。

用法：venv/bin/python pipeline/qc_check.py <名稱>
輸出：stdout 報告（問題段清單）。不修改任何檔案。
"""
import json
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REFUSAL_MARKS = ["抱歉", "無法轉寫", "無法辨識", "作為AI", "作為 AI", "語言模型", "I cannot", "I'm sorry"]

def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    name = sys.argv[1]
    gt_path = os.path.join(BASE, "drafts", name, "gemini_transcript.json")
    dr_path = os.path.join(BASE, "drafts", name, "draft.json")
    gt = json.load(open(gt_path, encoding="utf-8"))
    dr = json.load(open(dr_path, encoding="utf-8"))
    drafts = {d["id"]: d for d in dr}

    issues, model_count, ok_count = [], {}, 0
    for k, v in sorted(gt.items(), key=lambda x: int(x[0])):
        d = drafts[int(k)]
        dur = d["end"] - d["start"]
        t = v.get("text", "")
        model_count[v.get("model")] = model_count.get(v.get("model"), 0) + 1
        if not v.get("ok"):
            issues.append(f"[{k}] 未完成: {str(v.get('err'))[:60]}")
            continue
        ok_count += 1
        cps = len(t.replace(" ", "")) / dur if dur else 0
        if not t:
            issues.append(f"[{k}] 空文字")
        elif cps < 1.2:
            issues.append(f"[{k}] 過短 {len(t)}字/{dur:.0f}s={cps:.1f}字/秒: {t[:40]}")
        elif cps > 6.5:
            issues.append(f"[{k}] 過長 {len(t)}字/{dur:.0f}s={cps:.1f}字/秒: {t[:40]}")
        for m in REFUSAL_MARKS:
            if m in t:
                issues.append(f"[{k}] 疑似拒答（含「{m}」）: {t[:50]}")
                break

    print(f"完成 {ok_count}/{len(gt)} 段 | 模型分布: {model_count}")
    print(f"問題段: {len(issues)}")
    for i in issues:
        print(" ", i)
    return 0

if __name__ == "__main__":
    sys.exit(main())
