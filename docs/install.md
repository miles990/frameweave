# 安裝、部署與升級

## 環境

建議 Python 3.12、64 位元 CPU、Git 與能執行 libx264 和 AAC 的 FFmpeg。macOS Apple Silicon 為實測環境。CPU 推論無需 CUDA。以短片開始，兩倍長寬產生四倍像素，長片可能耗時且耗記憶體。保留可容納兩份輸出的可用空間。專案不啟動常駐服務。

macOS 有 Homebrew 時可執行以下指令。

```sh
brew install git ffmpeg python@3.12
```

Ubuntu 24.04 可用以下指令準備環境。

```sh
sudo apt update
sudo apt install git ffmpeg python3.12 python3.12-venv
```

兩平台共用下列步驟。使用一般帳號，避免在系統 Python 安裝套件。

```sh
git clone https://github.com/miles990/frameweave.git
cd frameweave
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install .
ffmpeg -version
ffprobe -version
frameweave setup
frameweave demo sample.mp4
frameweave inspect sample.mp4
frameweave run sample.mp4 runs/check
```

成功時會列出新產生的 compare.html 路徑。用瀏覽器開啟，按不同幀號，拖曳分隔線，點「播放成片」。沒有聲音的輸入也能處理。macOS 可執行 `open runs/check/compare.html`。

若使用 uv，可用 `uv venv --python 3.12`、`source .venv/bin/activate`、`uv pip install .` 取代建立虛擬環境和 pip 安裝的步驟。Finder 啟動器優先使用 uv，其次使用 PATH 中的 python3，需 3.11 以上。若系統攔阻腳本，先檢查內容與來源，再使用上方終端機流程。

## 離線工作站

在相同作業系統、架構與 Python 版本的連網機器上準備套件。FFmpeg 需另行安裝。只搬移可信任來源的套件，模型使用前會再驗證雜湊。

```sh
python -m pip wheel . -w wheelhouse
FRAMEWEAVE_HOME="$PWD/weights" frameweave setup
```

將 wheelhouse 與 weights 資料夾搬到離線機器，在已啟用的虛擬環境執行以下指令。

```sh
python -m pip install --no-index --find-links wheelhouse frameweave-local
export FRAMEWEAVE_HOME="$PWD/weights"
frameweave run input.mp4 runs/offline
```

若未指定 FRAMEWEAVE_HOME，模型存放在 ~/.cache/frameweave。原尺寸模式只需執行 `frameweave run input.mp4 runs/native --scale 1`。預設不向外部服務送出資料。

## 選用的推論服務

已有本機 ComfyUI 時，將其綁定 127.0.0.1，確認預設連接埠 8188。可在獨立環境依 [ComfyUI 專案](https://github.com/Comfy-Org/ComfyUI) 安裝，從該專案目錄以 `python main.py --listen 127.0.0.1 --port 8188` 啟動。只需要內建 LoadImage、ImageSharpen 和 PreviewImage。先用合成片測試。

```sh
frameweave run sample.mp4 runs/comfy --comfy 8188 --profile both
```

此模式為逐幀 HTTP 往返，速度較慢。ComfyUI 會持有暫存 PNG、預覽與佇列紀錄，請使用私人實例並自行管理其暫存目錄。工具不清除共享歷史。執行中斷可能留下已送出的工作。

已有本機 OpenAI 相容服務時，需支援 POST /v1/chat/completions，預設請求 gpt-astra-6.3，可用 --model 改為伺服器實際提供的 ID。可透過環境變數 FRAMEWEAVE_KEY 提供本機服務金鑰。請勿把金鑰提交到版本庫。以下連接埠僅為範例。

```sh
frameweave run sample.mp4 runs/plan --planner 8800 --comfy 8188
```

另有 `--planner llm` 給提供 `llm batch --labels` 且回傳 JSONL output 欄位的本機命令。這是特定主機的整合，並非所有同名工具皆相容。先確認它使用本機模型。只傳數值和固定任務說明。ComfyUI 與模型服務可各自啟用。

## 升級與移除

保留輸出資料夾，在乾淨工作樹執行 `git pull --ff-only`，重新啟用環境並安裝 `python -m pip install --upgrade .`，再跑 demo。要回退請在另一目錄 checkout 已驗證的版本重建環境。移除時可刪除專用虛擬環境、模型快取及程式目錄，先搬走 runs 內想保留的結果。沒有系統服務需要卸載。
