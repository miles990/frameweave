"""Reference-based check on a reproducible, noisy moving pattern."""

import subprocess as sp
import tempfile
from pathlib import Path

import cv2 as cv
import numpy as np

from frameweave.engine import gray, video


def benchmark():
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        clean = root / "clean.mp4"
        noisy = root / "noise.mp4"
        sp.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=s=320x180:r=12:d=2",
                "-vf",
                "gblur=sigma=0.85",
                "-c:v",
                "libx264",
                "-crf",
                "13",
                str(clean),
            ],
            check=True,
        )
        sp.run(["frameweave", "demo", str(noisy)], check=True)
        sp.run(["frameweave", "run", str(noisy), str(root / "out")], check=True)

        def quality(f):
            return np.mean(
                [
                    cv.PSNR(
                        gray(a),
                        gray(cv.resize(b, (320, 180), interpolation=cv.INTER_AREA)),
                    )
                    for a, b in zip(video(clean), video(f), strict=True)
                ]
            )

        before = quality(noisy)
        after = quality(root / "out/restored.mp4")
        print(f"Mean Y PSNR before {before:.2f} dB after {after:.2f} dB")
        if after <= before:
            raise RuntimeError("No denoising gain")


if __name__ == "__main__":
    benchmark()
