# 台語語料收集管線 — 專案狀態

更新：2026-12-18 23:58（第一次煙囪測試進行中）

## 🔄 當前狀態（新 session 接手必讀）
- 測試影片：民視台灣學堂「台語十件事」24:19（720p，inbox/ 內，無官方字幕檔、有畫面內嵌字幕）
- 已完成：音訊 16k（media/ftv_taiyu10/audio.wav）、VAD 切句 54 段（segments/ftv_taiyu10/）、model.bin 下載完成（models/zhtw/ 3.6GB）
- 草稿 ASR：**正在背景跑 proc_407758165223**；若新 session 開始時沒有 drafts/ftv_taiyu10/draft.json，代表原 session 結束時被砍掉，重跑：
  `cd workspace/Taiwan-Tongues-ASR-CE && venv/bin/python pipeline/draft_asr.py ftv_taiyu10`（CPU 25–40 分，draft.json 完成時才寫入，中途沒有斷點）
- OCR 內嵌字幕：**使用者還沒裝 tesseract**。裝好後跑：
  `venv/bin/python pipeline/ocr_subs.py ftv_taiyu10`（每秒 1 張約 1450 張，CPU 5–15 分；會產出 media/ftv_taiyu10/ocr.srt，校正頁自動帶入）
  → ocr_subs.py 抽畫面來源是 media/ftv_taiyu10/video.mp4（已建符號連結指向 inbox 原片 720p）
- 校正頁啟動：`venv/bin/python pipeline/correct_app.py ftv_taiyu10 5001` → http://127.0.0.1:5001
- 一條龍（inbox 丟新檔）：`venv/bin/python pipeline/run.py <檔名>`
- inbox 放檔路徑（Windows）：\\wsl.localhost\Ubuntu-26.04\home\oa312\workspace\Taiwan-Tongues-ASR-CE\inbox

## 定位
用 Taiwan-Tongues ASR CE（fork）的模型＋訓練腳本，建立「台語影片 → 草稿逐字稿 → 人工校正 → train.tsv」的語料收集迴圈，長期目標：累積真實台語口語語料，微調自己的台語 ASR（基底 whisper-large-v3，不是官方的 v2）。

## 為什麼做（背景決策）
- 開源台語語料全加起來約 50h 且幾乎全是朗讀（Common Voice nan-TW 24h、TAT 100h 需付費、SuiSiann 20h 單一女聲、TG-ASR 30h 有配樂）；自然口語 ≈ 0。
- 官方模型（v1.0，whisper-large-v2 微調）輸出台灣華語非台語正字（issue #11）。
- 官方訓練語料從未公開（2026-12 資料集爭議），公開的只有示範語料（Common Voice 22.0 改格式＋自製客語 TTS，CC0）。
- 台語標註核心難題：連續變調、文白異讀、腔口、用字 — 需要母語者＋先定案的標註規範。

## repo 處理
- fork: https://github.com/thwsby2009-blip/Taiwan-Tongues-ASR-CE（upstream 已設）
- 本地瘦身 commit bd65f47：移除 api/、.github/、results.sarif、start_app.log
- 保留：train_asr.py、cer.py、evaluate_asr.py、train.sh、sample_corpus/、LICENSE（Apache 2.0，義務保留）
- 授權狀態：程式碼 Apache 2.0（2026-12-16 從 TRAIL 0.1 改）、示範語料 CC0-1.0

## 管線（pipeline/）
1. `download.sh <URL> [名稱]` — yt-dlp 抓音訊（16k mono wav）＋官方字幕（srt）＋metadata → media/<名稱>/
2. `prepare.py <名稱>` — VAD 切句（0.8–28s，合併近段）→ segments/<名稱>/seg_XXXX.wav + segments.tsv
3. `draft_asr.py <名稱>` — faster-whisper 跑草稿（**condition_on_previous_text=False、without_timestamps=True**，issue #25 教訓）→ drafts/<名稱>/draft.json
4. `correct_app.py <名稱> [port]` — Flask 校正頁（音檔＋字幕帶入＋逐段編輯/略過），儲存回 draft.json，匯出 corpus_out/<名稱>/train.tsv
5. train.tsv 格式與 sample_corpus 一致（path\tsentence），可直接餵 train_asr.py

## 模型
- models/zhtw/ = adi-gov-tw/Taiwan-Tongues-ASR-CE-v1.0（CTranslate2，~3GB，不進 git）
- 用法：faster-whisper，CPU int8（無 GPU）
- 已知：language 代碼 nan 不被接受，台語跑時用 --lang zh（issue #8）

## 驗證方法論（沿用 Staylocal 紀律）
- CER 用真實 generation 計算，不用 teacher-forced（shooding/taiwan-finetune 的教訓）
- 「腳本跑通」≠「品質驗收」，數值＋母語者聽感都要
- 每批影片記錄改動比例 = 該批素材的實測錯誤率

## 環境
- WSL，venv：faster-whisper 1.2.1、flask 3.1.3、yt-dlp 2026.12.12、huggingface_hub 2.8（CLI 是 `hf`，沒有 huggingface-cli）
- 硬體：i7-4770/8GB 無GPU — CPU int8 推論，30 分鐘影片約 1–2 小時，掛夜間批次

## 待辦
- [ ] 煙囪測試：挑一支有官方台語字幕的影片（民視台語新聞/公視台語台）跑通全流程
- [ ] 標註規範 v0（變調記不記、文白選擇、用字表）— 先 100 句試標
- [ ] 10–20h 語料後：v3-turbo LoRA 微調（Kaggle T4，照 shooding/taiwan-finetune pipeline）
- [ ] 台語正字/台羅雙輸出決策（收資料前定案，否則作廢）

## 教訓記錄
- huggingface_hub 2.x CLI 改名 hf，huggingface-cli 不存在
- faster-whisper VAD 回傳樣本索引（15kHz 樣本，非秒），換算要除 SR
