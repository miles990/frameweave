# 驗收與可重現測試

測試使用合成片，不含個人影片。實測環境為 macOS Apple Silicon、Python 3.12、OpenCV contrib 4.14、ComfyUI 0.49.2。數值會隨編碼器和版本浮動。以下為開發者自測，未在其他作業系統或真人盲測中驗證。

## 自動測試

從已安裝並啟用的專案環境執行以下指令。

```sh
python -m unittest discover -s tests -v
frameweave setup
python tests/benchmark.py
```

五項測試涵蓋四種判斷分支、輕度高斯模糊文字圖的 PSNR 改善、無效權重與非法模型回覆、原件位元不變、拒絕覆寫、雙次失敗不發布成片、無聲影片及 30000/1001 幀率保留。

基準測試使用兩段同樣的 testsrc2，皆加入 0.85 高斯模糊，其中一段再加入固定種子的噪點。比較修復前後與無噪點版本的灰階 PSNR。輸出先用區域平均縮回原尺寸，再計算每一幀 PSNR 並取算術平均。分數從 23.94 dB 提高到 26.64 dB。這只驗證對該合成噪點的改善，不驗證超解析度能還原真實高頻細節，也不代表對各類影片均有效。

## 正式入口與反例

```sh
frameweave demo check.mp4
frameweave run check.mp4 runs/default
frameweave run check.mp4 runs/retry --limit 6
frameweave run check.mp4 runs/reject --limit 0
```

1. 預設輸出 640×360、24 幀、12 fps，有聲。Chrome 開啟 compare.html，切換至第三個影格按鈕，拖動分隔線，點播放並確認時間前進。
2. 測試機首次 drift 5.329、jump 7.202，在門檻 6 觸發重試。降低強度後 4.237、5.639，第二次通過。不同環境可依實際數值調整實驗門檻。
3. 門檻 0 在此合成片預期回傳非零，只有 report.json 及兩次拒絕紀錄。重用 runs/default 也應被拒絕。

## 可選服務

```sh
frameweave run check.mp4 runs/nodes --profile both --comfy 8188
frameweave run check.mp4 runs/model --planner llm
```

本機 ComfyUI 實測處理 24 幀，混合後 drift 4.344、jump 5.312。先前未混合版本的 jump 達 19.813，故降低節點影像佔比。測試機的 llm batch 介面選擇 noise。未實測通用 HTTP 模型服務的成功回應。沒有部署雲端服務或進行長片壓力測試。

## v0.2 圖片比較

第六項單元測試涵蓋 JPEG、透明 PNG、WebP、奇數尺寸、無模型放大與互斥參數。`python tests/photo_benchmark.py` 以 640×400 的文字、圓環和線條圖縮小一半，再以不同路徑放大，計算相對原圖的 RGB PSNR。表內單位為 dB。

| 輸入 | 雙三次 | 降噪再雙三次 | FSRCNN | 降噪再 FSRCNN |
|---|---:|---:|---:|---:|
| 乾淨縮圖 | 24.92 | 24.85 | 27.86 | 27.92 |
| 加入標準差 12 的高斯噪點 | 23.16 | 23.91 | 25.41 | 26.35 |

這是合成測試，無法代表人像、自然景物或主觀偏好。高分也無法證明細節是真實的。

第七項測試模擬本機 HTTP 介面，驗證預設 gpt-astra-6.3 與自訂 ID、報告欄位及輸入路徑未送出。未以該預設 ID 的真實權重進行推論。
