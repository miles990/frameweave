"""Compare zoom paths against a known test chart, not a subjective score."""

import subprocess as sp
import tempfile
from pathlib import Path

import cv2 as cv
import numpy as np


def main():
    x = np.full((400, 640, 3), 224, np.uint8)
    cv.putText(
        x,
        "FRAME  24",
        (32, 100),
        cv.FONT_HERSHEY_DUPLEX,
        3,
        (25, 60, 125),
        4,
        cv.LINE_AA,
    )
    for i in range(20, 175, 8):
        cv.circle(x, (200, 310), i, (40, 80, 120), 2, cv.LINE_AA)
    for i in range(18):
        cv.line(
            x,
            (382 + i * 12, 140),
            (410 + i * 12, 366),
            (70, 24, 40),
            1 + i // 4,
            cv.LINE_AA,
        )
    small = cv.resize(x, (320, 200), interpolation=cv.INTER_AREA)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for sigma in (0, 12):
            y = np.clip(
                small + np.random.default_rng(42).normal(0, sigma, small.shape), 0, 255
            ).astype(np.uint8)
            src = folder / "source.png"
            cv.imwrite(str(src), y)
            for profile in ("clean", "noise"):
                for ai in (False, True):
                    output = folder / f"{sigma}-{profile}-{ai}"
                    sp.run(
                        [
                            "frameweave",
                            "run",
                            src,
                            output,
                            "--profile",
                            profile,
                            "--scale",
                            "2",
                        ]
                        + ([] if ai else ["--no-ai"]),
                        check=True,
                        stdout=sp.DEVNULL,
                    )
                    result = cv.imread(str(output / "restored.png"))
                    print(
                        sigma,
                        profile,
                        "FSRCNN" if ai else "Bicubic",
                        round(cv.PSNR(x, result), 2),
                    )


if __name__ == "__main__":
    main()
