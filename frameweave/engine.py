import base64
import json
import subprocess as sp
import tempfile
from fractions import Fraction
from pathlib import Path

import cv2 as cv
import numpy as np

from . import backends as be
from . import stills


def probe(path):
    d = json.loads(
        sp.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)]
        )
    )
    v = next((i for i in d["streams"] if i["codec_type"] == "video"), None)
    if not v:
        raise ValueError("No video stream")
    if v.get("color_transfer") in ("smpte2084", "arib-std-b67") or v.get(
        "field_order", "unknown"
    ) not in ("progressive", "unknown"):
        raise ValueError("Use progressive SDR")
    rate = Fraction(v["avg_frame_rate"])
    if not 0 < rate <= 240 or abs(float(rate - Fraction(v["r_frame_rate"]))) > 0.01:
        raise ValueError("Expected constant frame rate")
    if v.get("sample_aspect_ratio", "1:1") not in ("1:1", "0:1", "N/A"):
        raise ValueError("Expected square pixels")
    audio = next((i for i in d["streams"] if i["codec_type"] == "audio"), None)
    if (
        audio
        and abs(float(audio.get("start_time", 0)) - float(v.get("start_time", 0)))
        > 0.05
    ):
        raise ValueError("Align audio and video start times first")
    return v, rate, audio is not None


def gray(x):
    return cv.cvtColor(x, cv.COLOR_BGR2GRAY)


def stats(x):
    g = gray(x)
    # Estimate residual on the flatter half of the image.
    grad = cv.morphologyEx(
        cv.GaussianBlur(g, (5, 5), 1), cv.MORPH_GRADIENT, np.ones((3, 3), np.uint8)
    )
    flat = grad <= np.median(grad)
    noise = np.median(cv.absdiff(g, cv.medianBlur(g, 3))[flat]) * 1.48
    return [noise, cv.Laplacian(cv.medianBlur(g, 3), cv.CV_32F).var()]


def choose(s):
    noisy = s["noise"] >= 4
    soft = s["laplacian"] < 95
    return ("both" if soft else "noise") if noisy else ("soft" if soft else "clean")


def inspect(path):
    if path.suffix.lower() in (
        ".jpg",
        ".jpeg",
        ".png",
        ".webp",
        ".bmp",
        ".tiff",
        ".tif",
    ):
        x, alpha = stills.read(path)
        metrics = dict(zip(["noise", "laplacian"], np.round(stats(x), 2).tolist()))
        return dict(
            kind="photo",
            width=x.shape[1],
            height=x.shape[0],
            alpha=alpha is not None,
            metrics=metrics,
            profile=choose(metrics),
        )
    v, rate, sound = probe(path)
    cap = cv.VideoCapture(str(path))
    try:
        count = int(v.get("nb_frames", 0))
        frames = []
        for i in sorted(
            set(np.linspace(0, max(count - 1, 0), min(count or 1, 9), dtype=int))
        ):
            if i:
                cap.set(cv.CAP_PROP_POS_FRAMES, int(i))
            ok, x = cap.read()
            if ok:
                frames.append(stats(x))
        if not frames:
            raise ValueError("Cannot decode input")
        values = dict(
            zip(["noise", "laplacian"], np.median(frames, axis=0).round(2).tolist())
        )
        return dict(
            fps=str(rate),
            audio=sound,
            frames=count,
            samples=len(frames),
            metrics=values,
            profile=choose(values),
        )
    finally:
        cap.release()


def deblur(x, strength):
    # Two residual back-projection steps with a mild Gaussian PSF.
    original = x.astype(np.float32)
    estimate = original.copy()
    for _ in range(2):
        error = original - cv.GaussianBlur(estimate, (5, 5), 0.9)
        estimate += 0.75 * strength * cv.GaussianBlur(error, (5, 5), 0.9)
    return np.clip(estimate, 0, 255).astype(np.uint8)


def transform(x, plan, net, port, strength):
    y = x
    if plan in ("noise", "both"):
        y = cv.bilateralFilter(x, 5, 26 * strength, 3)
    if plan in ("soft", "both"):
        a = 0.48 * strength
        y = be.sharpen(port, y, a) if port else deblur(y, strength)
    if net == "cubic":
        return cv.resize(y, None, fx=2, fy=2, interpolation=cv.INTER_CUBIC)
    if net:
        z = stills.upscale(net, y)
        y = cv.addWeighted(
            z,
            strength,
            cv.resize(y, None, fx=2, fy=2, interpolation=cv.INTER_CUBIC),
            1 - strength,
            0,
        )
    return y


def video(path):
    cap = cv.VideoCapture(str(path))
    try:
        while True:
            ok, x = cap.read()
            if not ok:
                break
            yield x
    finally:
        cap.release()


def encode(src, dst, info, plan, net, port, strength):
    stream = None
    count = 0
    try:
        for x in video(src):
            y = transform(x, plan, net, port, strength)
            if stream is None:
                h, w = y.shape[:2]
                if w % 2 or h % 2:
                    raise ValueError("H.264 needs even output dimensions")
                stream = sp.Popen(
                    [
                        "ffmpeg",
                        "-nostdin",
                        "-v",
                        "error",
                        "-f",
                        "rawvideo",
                        "-pix_fmt",
                        "bgr24",
                        "-s",
                        f"{w}x{h}",
                        "-r",
                        info["fps"],
                        "-i",
                        "pipe:0",
                        "-i",
                        str(src),
                        "-map",
                        "0:v",
                        "-map",
                        "1:a:0?",
                        "-map_metadata",
                        "-1",
                        "-map_chapters",
                        "-1",
                        "-c:v",
                        "libx264",
                        "-crf",
                        "16",
                        "-threads",
                        "4",
                        "-pix_fmt",
                        "yuv420p",
                        "-c:a",
                        "aac",
                        "-b:a",
                        "192k",
                        "-movflags",
                        "+faststart",
                        str(dst),
                    ],
                    stdin=sp.PIPE,
                )
            stream.stdin.write(y.tobytes())
            count += 1
            if count % 100 == 0:
                print(f"Rendered {count} frames", flush=True)
    finally:
        if stream:
            try:
                stream.stdin.close()
            finally:
                code = stream.wait()
    if not count or code or (info["frames"] and count != info["frames"]):
        raise ValueError("Incomplete encode")
    return count


def jpeg(x):
    return base64.b64encode(
        cv.imencode(".jpg", x, [cv.IMWRITE_JPEG_QUALITY, 94])[1]
    ).decode()


def audit(src, dst, count, info):
    _, rate, sound = probe(dst)
    if str(rate) != info["fps"] or sound != info["audio"]:
        raise ValueError("Stream mismatch")
    sp.run(
        ["ffmpeg", "-v", "error", "-xerror", "-i", str(dst), "-f", "null", "-"],
        check=True,
    )
    prev = None
    drift = jump = 0.0
    shots = []
    n = 0
    indices = set(np.linspace(0, count - 1, min(count, 7), dtype=int))
    for i, (x, y) in enumerate(zip(video(src), video(dst), strict=True)):
        n += 1
        small = cv.resize(y, (x.shape[1], x.shape[0]), interpolation=cv.INTER_AREA)
        residual = gray(small).astype(np.int16) - gray(x)
        drift = max(drift, float(np.mean(abs(residual))))
        if prev is not None:
            jump = max(jump, float(np.mean(abs(residual - prev))))
        prev = residual
        if i in indices:
            h, w = y.shape[:2]
            size = (min(1120, w), max(1, int(h * min(1120, w) / w)))
            shots.append(
                [
                    i,
                    jpeg(cv.resize(x, size, interpolation=cv.INTER_CUBIC)),
                    jpeg(cv.resize(y, size, interpolation=cv.INTER_AREA)),
                ]
            )
    if n != count:
        raise ValueError("Frame count mismatch")
    return dict(frames=n, drift=round(drift, 3), jump=round(jump, 3)), shots


def analyze(src, planner=None, model=None, profile="auto"):
    info = inspect(src)
    m = info["metrics"]
    use = planner and profile == "auto"
    info["recommended"] = (
        profile
        if profile != "auto"
        else be.advise(planner, m, model)
        if use
        else info["profile"]
    )
    info["requested_model"] = (
        ("llm/main" if planner == "llm" else model) if use else None
    )
    info["observations"] = [
        "平坦區噪點達門檻，建議降噪" if m["noise"] >= 4 else "平坦區噪點低於門檻",
        "邊緣能量偏低，可能失焦或原本就少紋理"
        if m["laplacian"] < 95
        else "邊緣能量足夠，未觸發銳化規則",
    ]
    info["caution"] = "僅評估畫質，無法判斷缺失內容。建議先檢查細線與紋理。"
    return info


def run(args):
    src = args.input.resolve(strict=True)
    out = args.output
    info = analyze(src, args.planner, args.model, args.profile)
    plan = info["recommended"]
    photo = info.get("kind") == "photo"
    net = ("cubic" if args.no_ai else be.model()) if args.scale == 2 else None
    if photo:
        x, alpha = stills.read(src)
    if args.comfy and plan not in ("soft", "both"):
        print("No sharpening requested. ComfyUI skipped.")
    cv.setNumThreads(4)
    out.mkdir(parents=True, exist_ok=False)
    report = dict(
        limit=args.limit,
        no_ai=args.no_ai,
        input=info,
        profile=plan,
        scale=args.scale,
        comfy=bool(args.comfy and plan in ("soft", "both")),
        requested_model=("llm/main" if args.planner == "llm" else args.model)
        if args.profile == "auto"
        else None,
        planner=bool(args.planner and args.profile == "auto"),
        attempts=[],
    )
    print(json.dumps(report), flush=True)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        for k, strength in enumerate([1, 0.45]):
            if photo:
                path = Path(tmp) / f"{k}.png"
                y = stills.write(
                    path, transform(x, plan, net, args.comfy, strength), alpha
                )
                small = cv.resize(
                    y, (x.shape[1], x.shape[0]), interpolation=cv.INTER_AREA
                )
                drift = float(cv.absdiff(gray(small), gray(x)).mean())
                score = dict(frames=1, drift=round(drift, 3), jump=0)
                h, w = y.shape[:2]
                size = (min(1600, w), max(1, int(h * min(1600, w) / w)))
                shots = [
                    [
                        0,
                        jpeg(cv.resize(x, size, interpolation=cv.INTER_CUBIC)),
                        jpeg(cv.resize(y, size, interpolation=cv.INTER_AREA)),
                    ]
                ]
            else:
                path = Path(tmp) / f"{k}.mp4"
                count = encode(src, path, info, plan, net, args.comfy, strength)
                score, shots = audit(src, path, count, info)
            score.update(
                strength=strength,
                accepted=score["drift"] <= args.limit and score["jump"] <= args.limit,
            )
            report["attempts"].append(score)
            print(score, flush=True)
            (out / "report.json").write_text(json.dumps(report, indent=2))
            if score["accepted"]:
                path.replace(out / ("restored.png" if photo else "restored.mp4"))
                break
        else:
            raise ValueError(
                "Quality gate failed twice. See report.json. No output promoted."
            )
    page = Path(__file__).with_name("report.html").read_text(encoding="utf8")
    (out / "compare.html").write_text(
        page.replace("__DATA__", json.dumps([report, shots])), encoding="utf8"
    )
    print((out / "compare.html").resolve().as_uri())
