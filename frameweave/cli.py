import argparse
import json
import re
import subprocess as sp
import sys
from pathlib import Path

from . import backends, engine


def demo(path):
    path = path.resolve()
    if path.exists():
        raise FileExistsError(path)
    sp.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-n",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=s=320x180:r=12:d=2",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=330:duration=2",
            "-vf",
            "gblur=sigma=0.85,noise=alls=36:allf=t:all_seed=73",
            "-af",
            "volume=0.18",
            "-c:v",
            "libx264",
            "-crf",
            "13",
            "-c:a",
            "aac",
            str(path),
        ],
        check=True,
    )


def main():
    p = argparse.ArgumentParser(description="Frameweave | local SDR restoration")
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("setup", help="download and verify FSRCNN x2")
    for key in ("demo", "inspect", "run"):
        cmd = sub.add_parser(key)
        cmd.add_argument("input", type=Path)
        if key != "demo":
            cmd.add_argument(
                "--planner",
                metavar="PORT_OR_llm",
                help="local OpenAI-compatible port or llm command",
            )
            cmd.add_argument(
                "--model", help=f"HTTP planner model (default {backends.DEFAULT_MODEL})"
            )
    cmd.add_argument("output", type=Path, help="new directory")
    cmd.add_argument(
        "--scale", type=int, choices=[1, 2], help="default 2 or 1 with --no-ai"
    )
    cmd.add_argument(
        "--profile", choices=["auto", "noise", "soft", "both", "clean"], default="auto"
    )
    cmd.add_argument(
        "--comfy", type=int, metavar="PORT", help="use local ComfyUI for sharpening"
    )

    cmd.add_argument(
        "--limit",
        type=float,
        default=9,
        help="maximum drift and temporal jump in luma units",
    )
    cmd.add_argument(
        "--no-ai", action="store_true", help="rules and classical filters only"
    )

    a = p.parse_args()
    try:
        if a.action == "setup":
            backends.setup()
        elif a.action == "demo":
            demo(a.input)

        else:
            if a.action == "run" and not 0 <= a.limit <= 255:
                raise ValueError("Limit must be 0 to 255")
            if a.model is not None and (
                not a.planner
                or a.planner == "llm"
                or getattr(a, "profile", "auto") != "auto"
            ):
                raise ValueError("--model requires --planner PORT and auto profile")
            if a.planner and a.planner != "llm":
                if not 1 <= int(a.planner) <= 65535:
                    raise ValueError("Invalid planner port")
                if a.model is None:
                    a.model = backends.DEFAULT_MODEL
                if not re.fullmatch(r"[a-zA-Z0-9._:/@+-]{1,180}", a.model):
                    raise ValueError("Invalid model ID")
            if a.action == "inspect":
                print(
                    json.dumps(
                        engine.analyze(
                            a.input.resolve(strict=True), a.planner, a.model
                        ),
                        indent=2,
                        ensure_ascii=False,
                    )
                )
                return 0
            if a.no_ai and (a.comfy is not None or a.planner is not None):
                raise ValueError("--no-ai disables external backends")
            if a.scale is None:
                a.scale = 1 if a.no_ai else 2
            engine.run(a)
    except Exception as e:
        print(f"frameweave: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
