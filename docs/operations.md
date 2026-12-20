# 使用介面、維運與故障排除

## CLI

| 指令或選項 | 用途 |
|---|---|
| frameweave setup | 下載固定版本 FSRCNN x2，驗證後寫入本機快取 |
| frameweave demo PATH | 建立兩秒的 320×180、12 fps 有聲測試片，不覆寫 |
| frameweave inspect INPUT | 顯示取樣數、幀率、幀數、音軌、指標與規則判斷 |
| frameweave run INPUT OUTPUT | 處理一支影片，OUTPUT 必須是尚未存在的目錄 |
| --scale 1 或 2 | 原尺寸或兩倍，預設 2 |
| --profile auto | 預設依數值判斷，可另指定規劃器 |
| --profile noise / soft / both / clean | 依次為降噪、輕度去模糊、兩者、跳過兩者。clean 仍會執行指定倍率與重新編碼 |
| --planner PORT 或 llm | 只在 auto 模式啟用，模型輸出不合法時停止 |
| --comfy PORT | 僅 soft 與 both 送出影格，其他模式不連線 |
| --limit N | 0 至 255，預設 9，兩項偏差共用上限 |

```sh
frameweave run input.mp4 runs/soft --profile soft --scale 1
frameweave run input.mp4 runs/denoise --profile noise
frameweave run input.mp4 runs/reference --profile clean --scale 1
```

命令成功回傳 0。失敗時讀取 stderr，使用不同輸出目錄重跑。腳本批次處理請檢查退出碼，逐一處理以免耗盡記憶體。取消可按 Ctrl+C，已送到 ComfyUI 的任務可能繼續執行。

## 成品與資料契約

- restored.mp4 是通過偏差檢查的輸出。
- compare.html 包含以小圖顯示的原片與成片。移動時請和 MP4 放在一起。分享報告等於分享原片的一部分。
- report.json 的 input 欄位含 fps 字串、audio 布林值、frames、samples、metrics 與規則 profile。頂層 profile 才是實際選擇。scale、comfy、planner 和 limit 記錄處理方式。attempts 陣列依執行順序記錄 frames、strength、drift、jump 和 accepted。選擇最後一筆檢查狀態。編碼前失敗可能沒有報告。
- 服務 API 固定使用 127.0.0.1，拒絕重新導向與環境 HTTP 代理。對 ComfyUI 呼叫 /upload/image、/prompt、/history/{id} 與 /view。每次 HTTP 請求逾時設定 60 秒，結果輪詢期限 120 秒。僅連至可信任的本機軟體，第三方服務可自行保留紀錄或另行連網。

## 已知限制和處置

| 情況 | 處理 |
|---|---|
| 找不到 FFmpeg、ffprobe 或 libx264 | 檢查 PATH 和 ffmpeg -encoders |
| 模型不符或 OpenCV 讀取錯誤 | 使用乾淨環境和專案依賴，避免同時安裝其他 cv2 套件。重新執行 setup。OpenCV 5.1 測試未能載入本專案的 TensorFlow 圖 |
| 有明顯光暈或細線變形 | 比較 --profile noise 和 --scale 1，查看原尺寸成片 |
| 超過兩次偏差檢查 | 檢閱 report.json，優先改用較保守的設定。不要用放寬門檻代替目視確認 |
| HTTP 401 或非法回應 | 確認端口、金鑰、模型 ID。可移除 --planner 使用規則 |
| ComfyUI 排隊或節點失敗 | 檢查相容節點與服務日誌。移除 --comfy 回到本機回投影 |
| 可變幀率、交錯、HDR、音畫起點不同 | 先在剪輯軟體輸出對齊的固定幀率逐行 SDR 副本。幀率檢查只比較容器標示，不保證能辨識所有 VFR |
| 長片或高解析度太慢 | 先試 5 秒短片、原尺寸和無外部節點的設定。未提供斷點續作 |

只在有權處理的媒體上操作。此工具不提供遮罩補繪、解除遮蔽或臉部重建。避免處理來路不明的播放清單，請用自包含的本機影片。不要把 CLI 直接包成公開上傳服務。

## 照片與免模型模式

```sh
frameweave inspect photo.jpg
frameweave run photo.jpg runs/photo --no-ai
frameweave run photo.jpg runs/classic --no-ai --scale 2
frameweave run photo.jpg runs/neural --scale 2
frameweave run input.mp4 runs/video --no-ai
```

JPEG、PNG、WebP、BMP、TIFF 支援單張 8-bit RGB、灰階或附透明度的影像。其他格式如 HEIC、RAW 請先另存為 sRGB PNG。輸出 restored.png，不複製 EXIF、GPS 或 ICC 描述檔，不做色彩管理。照片不需要 FFmpeg。若為照片，input.kind 為 photo，input 含 width、height、alpha、profile、metrics，沒有 fps。no_ai 為是否明確停用模型。--no-ai 預設倍率 1，可指定 2，不能同時指定 --planner 或 --comfy。取得安裝依賴後不用執行 setup。

## v0.3 選擇規劃模型

Mac 啟動器選「AI 放大 2×」後，可選自訂本機模型、規則規劃或已設定的 llm 主機指令。自訂欄位預填 gpt-astra-6.3 和 8800，請確認服務有這個 ID 且接受請求。若該服務需要金鑰，在已設定 FRAMEWEAVE_KEY 的終端機執行。無模型服務時請選規則規劃，仍可使用 FSRCNN。

CLI 的 --model 僅配合 --planner PORT 和 auto 分類。模型識別字可用英數字與 . _ : / @ + -，最多 180 字元。requested_model 記錄送出的 ID，無法證明伺服器內部實際使用哪套權重。--planner llm 仍使用主機設定的 main，不能指定其他模型。模型只會選濾鏡，不能接收照片、指定新節點或補繪。請求失敗不會切換模型。

## 先看分析再決定

```sh
frameweave inspect input.mp4
frameweave inspect input.mp4 --planner 8800 --model my-local-model
frameweave run input.mp4 runs/reviewed --profile noise
```

inspect 不寫成品。observations 列出量測對應的規則理由，並非模型的推理紀錄。profile 是規則選擇，recommended 是最後建議。兩者可能不同。若想完全沿用某次建議，將 recommended 的值放到 --profile，不需再呼叫模型。直接 run 也會先做相同分析，不需要安裝 Agent Skill。
