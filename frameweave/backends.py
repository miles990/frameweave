import hashlib
import json
import os
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

import cv2 as cv
import numpy as np
import requests

URL = "https://raw.githubusercontent.com/Saafke/FSRCNN_Tensorflow/6a4812c4ef1c4f5947d79beafa32a05a6eb4a94d/models/FSRCNN_x2.pb"
SHA = "366b33f0084c7b3f2bf6724f0a2c77bca94fcec9d7b6d72389d330073b380d5c"
CACHE = (
    Path(os.getenv("FRAMEWEAVE_HOME", Path.home() / ".cache/frameweave"))
    / "FSRCNN_x2.pb"
)


def verify(data):
    if hashlib.sha256(data).hexdigest() != SHA:
        raise ValueError("Invalid FSRCNN weights. Run frameweave setup")


def setup():
    r = requests.get(URL, timeout=45)
    r.raise_for_status()
    verify(r.content)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=CACHE.parent, delete=False) as f:
        f.write(r.content)
    os.replace(f.name, CACHE)
    print(CACHE)


def model():
    if not CACHE.exists():
        raise ValueError("Run frameweave setup first or use --scale 1")
    verify(CACHE.read_bytes())
    net = cv.dnn_superres.DnnSuperResImpl_create()
    net.readModel(str(CACHE))
    net.setModel("fsrcnn", 2)
    return net


def local(port, path, **kw):
    if not 1 <= port <= 65535:
        raise ValueError("Invalid port")
    with requests.Session() as s:
        s.trust_env = False
        r = s.request(
            "POST" if "json" in kw or "files" in kw else "GET",
            f"http://127.0.0.1:{port}{path}",
            timeout=60,
            allow_redirects=False,
            **kw,
        )
        if r.status_code != 200:
            raise RuntimeError(f"{path} returned {r.status_code}: {r.text[:240]}")
        return r


DEFAULT_MODEL = "gpt-astra-6.3"


def advise(port, stats, model=DEFAULT_MODEL):
    body = {
        "model": model,
        "temperature": 0,
        "max_tokens": 64,
        "messages": [
            {
                "role": "user",
                "content": "Choose one image filter profile. Reply with only clean (preserve), noise (bilateral denoise), soft (unsharp), both (denoise and sharpen). Noise above 4 suggests noise, laplacian variance below 95 suggests soft. Measurements: "
                + str(stats),
            }
        ],
    }
    if port == "llm":
        reply = subprocess.check_output(
            [
                "llm",
                "batch",
                "--labels",
                "clean,noise,soft,both",
                "-p",
                body["messages"][0]["content"],
            ],
            input=json.dumps(stats) + "\n",
            text=True,
            timeout=180,
        )
        name = json.loads(reply)["output"].strip().lower()
    else:
        key = os.getenv("FRAMEWEAVE_KEY")
        name = (
            local(
                int(port),
                "/v1/chat/completions",
                json=body,
                headers={"Authorization": "Bearer " + key} if key else {},
            )
            .json()["choices"][0]["message"]["content"]
            .strip()
            .lower()
        )
    if name not in ("clean", "noise", "soft", "both"):
        raise ValueError("Planner returned invalid profile")
    return name


def sharpen(port, x, amount):
    name = uuid.uuid4().hex + ".png"
    meta = local(
        port,
        "/upload/image",
        files={"image": (name, cv.imencode(".png", x)[1].tobytes(), "image/png")},
        data={"type": "temp"},
    ).json()
    if meta["type"] != "temp":
        raise ValueError("ComfyUI does not support temporary inputs")
    graph = {
        "1": {"class_type": "LoadImage", "inputs": {"image": meta["name"] + " [temp]"}},
        "2": {
            "class_type": "ImageSharpen",
            "inputs": {
                "image": ["1", 0],
                "sharpen_radius": 1,
                "sigma": 1.0,
                "alpha": amount,
            },
        },
        "3": {"class_type": "PreviewImage", "inputs": {"images": ["2", 0]}},
    }
    pid = local(port, "/prompt", json={"prompt": graph}).json()["prompt_id"]
    end = time.monotonic() + 120
    while time.monotonic() < end:
        time.sleep(0.12)
        item = local(port, "/history/" + pid).json().get(pid)
        if not item:
            continue
        if item["status"]["status_str"] != "success":
            raise RuntimeError("ComfyUI execution failed")
        info = item["outputs"]["3"]["images"][0]
        y = cv.imdecode(
            np.frombuffer(local(port, "/view", params=info).content, np.uint8),
            cv.IMREAD_COLOR,
        )
        if y is None or y.shape != x.shape:
            raise ValueError("Unexpected ComfyUI image")
        return cv.addWeighted(x, 0.75, y, 0.25, 0)
    raise TimeoutError("ComfyUI queue timed out")
