import json
import subprocess as sp
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2 as cv
import numpy as np

from frameweave.backends import advise, verify
from frameweave.engine import choose, deblur, probe, transform


class Flow(unittest.TestCase):
    def test_profiles(self):
        for n, l, profile in [
            (1, 140, "clean"),
            (6, 160, "noise"),
            (1, 24, "soft"),
            (5, 26, "both"),
        ]:
            self.assertEqual(choose(dict(noise=n, laplacian=l)), profile)

    def test_blur(self):
        x = np.zeros((96, 160, 3), np.uint8)
        cv.putText(x, "ABC", (8, 64), cv.FONT_HERSHEY_SIMPLEX, 2, (240, 240, 240), 3)
        y = cv.GaussianBlur(x, (5, 5), 0.9)
        self.assertGreater(cv.PSNR(x, deblur(y, 1)), cv.PSNR(x, y))
        self.assertTrue(np.array_equal(y, transform(y, "clean", None, None, 1)))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            verify(b"wrong")
        with patch("frameweave.backends.local") as post:
            post.return_value.json.return_value = {
                "choices": [{"message": {"content": "run unknown"}}]
            }
            with self.assertRaises(ValueError):
                advise("8800", {})

    def test_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "source file.mp4"
            sp.run(["frameweave", "demo", src], check=True)
            original = src.read_bytes()

            def run(name, *extra):
                return sp.run(
                    ["frameweave", "run", src, root / name, "--scale", "1", *extra],
                    capture_output=True,
                )

            result = run("ok")
            self.assertEqual(result.returncode, 0, result.stderr)
            f = root / "ok/restored.mp4"
            v, rate, audio = probe(f)
            self.assertEqual((v["width"], rate, audio), (320, 12, True))
            self.assertNotEqual(run("ok").returncode, 0)
            self.assertNotEqual(run("fail", "--limit", "0").returncode, 0)
            self.assertFalse((root / "fail/restored.mp4").exists())
            self.assertEqual(
                len(json.loads((root / "fail/report.json").read_text())["attempts"]), 2
            )
            self.assertEqual(src.read_bytes(), original)

    def test_silent(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "silent.mp4"
            dest = Path(tmp) / "out"
            sp.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=size=144x90:rate=30000/1001:duration=0.5",
                    str(src),
                ],
                check=True,
            )
            sp.run(["frameweave", "run", src, dest, "--scale", "1"], check=True)
            _, rate, sound = probe(dest / "restored.mp4")
            self.assertFalse(sound)
            self.assertEqual(str(rate), "30000/1001")

    def test_photos(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            x = np.zeros((95, 137, 4), np.uint8)
            x[:, :, 3] = np.arange(137)
            for ext in ["png", "jpg", "webp"]:
                src = root / ("still." + ext)
                cv.imwrite(str(src), x if ext == "png" else x[:, :, :3])
                sp.run(
                    ["frameweave", "run", src, root / ext, "--no-ai", "--scale", "2"],
                    check=True,
                    stdout=sp.DEVNULL,
                )
                image = cv.imread(str(root / ext / "restored.png"), cv.IMREAD_UNCHANGED)
                self.assertEqual(image.shape[:2], (190, 274))
                if ext == "png":
                    self.assertTrue(
                        np.array_equal(
                            image[:, :, 3], cv.resize(x[:, :, 3], (274, 190))
                        )
                    )
            self.assertNotEqual(
                sp.run(
                    [
                        "frameweave",
                        "run",
                        src,
                        root / "bad",
                        "--no-ai",
                        "--planner",
                        "llm",
                    ],
                    capture_output=True,
                ).returncode,
                0,
            )

    def test_model_selection(self):
        from frameweave.cli import main

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("frameweave.backends.local") as api,
        ):
            src = Path(tmp) / "test.png"
            cv.imwrite(str(src), np.zeros((80, 90, 3), np.uint8))
            api.return_value.json.return_value = {
                "choices": [{"message": {"content": "clean"}}]
            }
            for model in ["gpt-astra-6.3", "sample/custom:7b"]:
                dest = Path(tmp) / str(api.call_count)
                flags = [] if model.startswith("gpt") else ["--model", model]
                with patch(
                    "sys.argv",
                    [
                        "frameweave",
                        "run",
                        str(src),
                        str(dest),
                        "--scale",
                        "1",
                        "--planner",
                        "8800",
                        *flags,
                    ],
                ):
                    self.assertEqual(main(), 0)
                self.assertEqual(api.call_args.kwargs["json"]["model"], model)
                self.assertEqual(
                    json.loads((dest / "report.json").read_text())["requested_model"],
                    model,
                )
                self.assertNotIn(str(src), str(api.call_args))
