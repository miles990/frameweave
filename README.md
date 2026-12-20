# Frameweave

Local restoration for photos and short SDR clips. Inspect a clip, choose filters, run neural 2× enlargement, audit the encoded frames and compare the result offline. No server required for the default path.

**本機照片與影片修復代理** · 自動判斷降噪與輕微去模糊，使用 FSRCNN 放大兩倍，逐幀檢查編碼成片。偏差過大會降低強度再做一次。原始檔案保留在原處。

[安裝與部署](docs/install.md) · [原理與架構](docs/design.md) · [介面與疑難排解](docs/operations.md) · [測試與限制](docs/validation.md)

![Offline comparison of a synthetic test pattern](docs/preview.png)

## No AI required · 不下載模型也能用

After installing the package, skip setup for traditional filters. Photos need no FFmpeg. The same command detects still images and videos.

```sh
frameweave run photo.jpg runs/photo --no-ai
frameweave run movie.mp4 runs/movie --no-ai
frameweave run photo.jpg runs/bicubic --no-ai --scale 2
```

照片輸出 PNG，影片輸出 MP4。原尺寸保留構圖，兩倍放大可選傳統插值或神經網路。此工具不生成缺失物件。

## Quick start · 快速開始

Use Python 3.12, Git and FFmpeg with ffprobe, libx264 and AAC. On macOS with Homebrew run `brew install python@3.12 ffmpeg git`. Linux instructions are in the installation guide.

```sh
git clone https://github.com/miles990/frameweave.git
cd frameweave
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install .
frameweave setup
frameweave demo sample.mp4
frameweave run sample.mp4 runs/first
```

Open `runs/first/compare.html` locally. Drag the divider, pick another frame and click 播放成片 to play the MP4. Keep the HTML alongside the video. Choose a new output directory on each run.

macOS 也可從 Finder 啟動 `Frameweave.command`，首次使用會安裝相依套件，選取 AI 放大才需下載模型。選片後成品存至 `~/Movies/Frameweave/`，完成時自動開啟比對頁。執行任何下載的程式前請先檢閱原始碼。

## Your footage · 自己的影片

```sh
frameweave inspect "input.mp4"
frameweave run "input.mp4" runs/take01
frameweave run "input.mp4" runs/native --scale 1 --profile both
```

Start with a short copy. Designed for progressive SDR constant-rate video with square pixels and aligned audio. The output is an 8-bit H.264 MP4 with the first audio stream encoded to AAC when present. No subtitles, HDR preservation, motion deconvolution or recovery of hidden information. Estimated detail can be wrong. The comparison page contains actual frames and should be kept private.

預設由規則選擇流程，神經網路負責超解析度。可選用本機語言模型作判斷，並可讓 ComfyUI 執行銳化。只會呼叫固定處理節點。原尺寸模式不需模型。安裝時需網路，基本修復可離線。影片原件、報告、模型與生成結果不隨專案公開。

## Development

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
python tests/benchmark.py
```

The benchmark requires the weights from `frameweave setup`. See [validation](docs/validation.md) for a reproducible comparison. Review third-party terms separately for [FSRCNN weights](https://github.com/Saafke/FSRCNN_Tensorflow), OpenCV, FFmpeg and any optional runtime.

## License

[MIT](LICENSE) for this project. External models, tools and user footage retain their own terms.

## Choose the planner · 選擇規劃模型

```sh
frameweave run photo.jpg runs/planned --planner 8800
frameweave run photo.jpg runs/custom --planner 8800 --model my-local-model
```

An optional local HTTP planner defaults to the requested ID `gpt-astra-6.3`. This is a configurable identifier, with no bundled model or assumption that the server supports it. Without --planner the CLI uses rules. The planner receives metrics only. FSRCNN performs neural enlargement. No cloud endpoint is configured.
