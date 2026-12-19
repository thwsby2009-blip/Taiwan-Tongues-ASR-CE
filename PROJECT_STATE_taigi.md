# 台語語料收集管線 — 專案狀態

更新：2026-12-19 03:40（**6GB 已生效**：用戶執行 wsl --shutdown 後 Mem 5.8Gi/Swap 4Gi，實測確認；過程中清掉了 02:36 那條 proc_69ef0cbea982，draft.json 仍未落地。已重跑為 **proc_724c27f816e1**（03:38 起，同序列指令），這次 6GB＋4G swap 環境下跑。看守 cron `3dfe0575f224` 運作中，起跑/接力/完成/斷鏈/全滅都會發 Telegram。cronjob_manage 陷阱：create 帶 no_agent 參數會整組靜默丟棄 → 先 create（prompt+schedule）再 update 補 script/no_agent，deliver 不通就直接改 jobs.json）

## 🔄 當前狀態（新 session 接手必讀）
- 測試影片：民視台灣學堂「台語十件事」24:19（720p，inbox/ 內，無官方字幕檔、有畫面內嵌字幕）
- 已完成：音訊 16k（media/ftv_taiyu10/audio.wav）、VAD 切句 54 段（segments/ftv_taiyu10/）、model.bin 下載完成（models/zhtw/ 3.6GB）
- 草稿 ASR＋OCR：**✅ 皆完成**（proc_724c27f816e1 序列鏈全跑完：ASR 54 段耗 81.1 分（0.29x 即時，比早期估 25–40 分慢一倍以上）、OCR 1459 張畫面→159 條字幕；draft.json 04:57、ocr.srt 05:11 落地）
- 校正頁：**已啟動**（proc_78461e8d2e0c，port 5003）；`correct_app.py` 綁定已從 127.0.0.1 改 **0.0.0.0**（05:03，Windows 端才連得到；改檔前備份 correct_app.py.bak-20261219-0503）；Windows 瀏覽器開 **http://localhost:5003**（三路實測 HTTP 200：WSL 127.0.0.1／Win localhost／Win 172.26.216.55）
- 校正路線定案（2026-12-19 05:5x）：ChatGPT 只回「人工校正表」（I 欄全空未校）；OCR/Muse 抓字幕皆死路（Muse 確認抓不全）。**主力＝Gemini 聽寫**：`pipeline/gemini_transcribe.py`（新增，key=~/.ssh/tai-gemini.key，model gemini-3.7-flash，逐段落地可續跑）→ drafts/ftv_taiyu10/gemini_transcript.json；執行中 proc_d76c48f72ada（54 段約 1 小時，樣本品質佳：咱/遮爾/會當/佮 正宗口語）。完成後比對 ASR 草稿標低信心段 → 回填 ChatGPT 整合表 I 欄 → train.tsv
- **Gemini 聽寫 54/54 完成**（2026-12-19 07:0x）：三模型接力燒額度 — 3.7-flash×15（07:00 前額度盡 429）、3.6-flash×18、3.1-flash-lite×17+；`drafts/ftv_taiyu10/gemini_transcript.json` 全落地，QC 零問題（pipeline/qc_check.py 過：字數/時長合理、無拒答）。**train.tsv v0 已出**：corpus_out/ftv_taiyu10/train.tsv（54 段，格式同 sample_corpus）；模型來源記錄 drafts/ftv_taiyu10/model_map.json。lit​e 那 21 段額度重置後可重跑升級（--model 換回 flash 會自動只補該段？否：腳本跳過 ok 段，升級需先清 model_map 對應段）
- 待辦：①lite 段升級重聽 ②人工/母語者抽聽驗收 ③下一支影片（建議 10–20 分片，長度與額度桶更合拍）
- **事故＋修復（10:0x）**：校正頁「匯出」按鈕曾把 train.tsv 用 OCR 亂碼蓋掉（rows() 會把 ocr.srt 自動塞 ref；舊匯出邏輯 ref 優先）。已修 correct_app.py：匯出優先序＝人工 ref（ref_source≠"srt"）＞ gemini 聽寫 ＞ ASR 草稿，OCR 自動 ref 一律不採；新進程 proc_25b6b8a423e8，/export 實測「gemini 54 段」且 26–31 好文。拉丁雜訊段 21/30 已用 reset_segments.py＋lite 重聽洗淨；[2]thang/[18]hoo3 為台羅夾註可保留。pipeline 新增工具：qc_check.py／scan_latin.py／reset_segments.py／export_gemini_tsv.py
- 隔離檔：corpus_out/ftv_taiyu10/train.tsv.ocr-junk-20261219（OCR 亂碼誤匯出，勿用）
- **GitHub（2026-12-19 10:2x）**：origin 已改 SSH（git@github.com:thwsby2009-blip/Taiwan-Tongues-ASR-CE.git，HTTPS 無憑證；SSH 測試＝Hi thwsby2009-blip）。已推 2 commits（3dfdcc8 匯出修復＋.gitignore 排除 corpus_out/exports/inbox＝版權內容不進公開 repo；5081fa1 Gemini 聽寫線＋QC 工具組），遠端驗證＝5081fa1。逐字稿資料（corpus_out/train.tsv、exports/）僅存本地，private 備份待建
- **Private 語料備份已建（2026-12-19 10:35）**：`git@github.com:thwsby2009-blip/taiwan-tongues-corpus.git`（private 已驗證：未認證 404），本地鏡像 workspace/taiwan-tongues-corpus/，commit e46e508＝ftv_taiyu10 全套（train.tsv/gemini_transcript.json/model_map/draft_asr/segments.tsv/ocr.srt/exports 三檔）＋README 版權聲明。以後每支影片校正完要同步：cp 資料檔進對應子目錄 → commit → push
- 用戶手動轉寫 `exports/gemini.docx`（Gemini App 整理版，四段結構＋台羅標註）＝**章節地圖/術語表**，非 verbatim；已抓到 ASR 大誤聽：來賓段「自學共學」被 ASR 聽成「強化與阻絕/組合」（seg 26–31）。對照流程：gemini_transcript.json（verbatim 主體）× gemini.docx（地圖/術語）→ 回填整合表 → train.tsv
- 看守：cron `3dfe0575f224`（taigi_watch.sh，*/10，deliver=all→Telegram，靜默＝正常，起跑/接力/完成/斷鏈/全滅都會出聲）
- 看守：cron `baa7f4d4d7a6`（gemini_watch.sh，*/10，deliver=all→Telegram；Gemini 聽寫完成 54/54 或 mtime 停滯 >20 分才出聲，停滯通知含續跑指令；腳本兩份同步 workspace/scripts/＋~/.hermes/scripts/）
- OCR 內嵌字幕：tesseract + chi_tra 已裝（2026-12-19）。產出 media/ftv_taiyu10/ocr.srt，校正頁自動帶入
  → ocr_subs.py 抽畫面來源是 media/ftv_taiyu10/video.mp4（已建符號連結指向 inbox 原片 720p）
- 校正頁啟動：`venv/bin/python pipeline/correct_app.py ftv_taiyu10 5003` → http://127.0.0.1:5003（**勿用 5001/5002，那是 ERP 專用**；port 是參數、腳本沒寫死）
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
- cronjob_manage：create 同時帶 no_agent 會「整組參數靜默丟棄」（連 schedule 都算沒傳）→ 先 create(prompt+schedule)、update 補 script、update 補 no_agent；deliver 進不去就直接改 ~/.hermes/cron/jobs.json（Python + os.replace 原子寫），gateway 會即時載入
