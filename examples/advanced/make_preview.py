#!/usr/bin/env python3
"""Build the device, plan it, render an explode/hold/reassemble loop and assemble the previews.

    python make_preview.py --blender blender --out out

`--blender` takes the command that starts Blender (one or several words). Needs Pillow for the GIF.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parents[1] / "scripts"
INTERMEDIATE = HERE.parent / "intermediate"


def run(command):
    done = subprocess.run([str(c) for c in command], capture_output=True, text=True, encoding="utf-8",
                          errors="replace")
    keep = [l for l in done.stdout.splitlines() if l.startswith(("build_device", "blender_", "OK", "NOT OK", "note"))]
    print("\n".join(keep))
    if done.returncode:
        sys.exit(f"make_preview: {command[0]} failed\n{done.stdout[-2000:]}\n{done.stderr[-2000:]}")


def assemble(frames_dir: Path, out: Path, fps: float, width: int, still_frames, labels):
    from PIL import Image, ImageDraw
    paths = sorted(frames_dir.glob("frame_*.png"))
    images = [Image.open(p).convert("RGB") for p in paths]
    small = [i.resize((width, round(i.height * width / i.width)), Image.LANCZOS) for i in images]
    # One shared palette, built from the open and closed states, keeps colours stable between frames.
    sample = Image.new("RGB", (width * 2, small[0].height))
    sample.paste(small[0], (0, 0))
    sample.paste(small[len(small) // 2], (width, 0))
    palette = sample.quantize(colors=128, method=Image.MEDIANCUT)
    frames = [i.quantize(palette=palette, dither=Image.Dither.NONE) for i in small]
    frames[0].save(out / "explode-loop.gif", save_all=True, append_images=frames[1:],
                   duration=round(1000 / fps), loop=0, optimize=True)
    tile = (320, round(small[0].height * 320 / width))
    sheet = Image.new("RGB", (tile[0] * 3, (tile[1] + 22) * ((len(still_frames) + 2) // 3)), (14, 15, 18))
    draw = ImageDraw.Draw(sheet)
    for index, (number, label) in enumerate(zip(still_frames, labels)):
        x, y = (index % 3) * tile[0], (index // 3) * (tile[1] + 22)
        sheet.paste(images[number - 1].resize(tile, Image.LANCZOS), (x, y))
        draw.text((x + 8, y + tile[1] + 5), f"{label}  (frame {number}, {(number - 1) / fps:.2f} s)",
                  fill=(210, 214, 220))
    sheet.save(out / "explode-strip.jpg", quality=88, optimize=True)


def main():
    parser = argparse.ArgumentParser(description="Render the example explode loop and its preview files.")
    parser.add_argument("--blender", nargs="+", default=["blender"], help="command that starts Blender")
    parser.add_argument("--out", default="out", help="working folder")
    parser.add_argument("--fps", type=float, default=8)
    parser.add_argument("--width", type=int, default=480)
    parser.add_argument("--height", type=int, default=480)
    parser.add_argument("--samples", type=int, default=32)
    parser.add_argument("--azimuth", type=float, default=42)
    parser.add_argument("--elevation", type=float, default=20)
    parser.add_argument("--orbit", type=float, default=0.0, help="degrees; 0 keeps a loop seamless")
    parser.add_argument("--skip-render", action="store_true", help="only assemble previews from existing frames")
    args = parser.parse_args()
    out = Path(args.out).resolve()
    frames = out / "frames"
    blend, parts, plan = out / "device.blend", out / "parts.json", out / "plan.json"
    if not args.skip_render:
        for old in frames.glob("frame_*.png"):  # a longer earlier render would leave extra frames behind
            old.unlink()
        blender = [*args.blender, "-b", "-t", "4"]
        run([*blender, "--factory-startup", "--python-exit-code", "1", "--python",
             INTERMEDIATE / "build_device.py", "--", "--out", blend])
        run([*blender, blend, "--python-exit-code", "1", "--python", SCRIPTS / "blender_extract.py",
             "--", "--out", parts])
        run([sys.executable, SCRIPTS / "plan_explode.py", parts, "--config", INTERMEDIATE / "config.json",
             "--out", plan])
        run([*blender, blend, "--python-exit-code", "1", "--python", SCRIPTS / "blender_animate.py", "--",
             "--plan", plan, "--fps", args.fps, "--width", args.width, "--height", args.height,
             "--samples", args.samples, "--azimuth", args.azimuth, "--elevation", args.elevation,
             "--orbit", args.orbit, "--smooth", max(1, round(args.fps / 4)), "--render", frames,
             "--report", out / "report.json"])
    config = json.loads(plan.read_text(encoding="utf-8"))["config"]
    opened = config["hold_start_seconds"] + config["explode_seconds"]
    marks = [(0.0, "assembled"), (config["hold_start_seconds"] + 0.35 * config["explode_seconds"], "outer parts"),
             (config["hold_start_seconds"] + 0.65 * config["explode_seconds"], "staggered"),
             (opened + 0.3, "fully open"), (opened + config["hold_seconds"] + 0.5 * config["reassemble_seconds"],
                                            "reassembling")]
    count = len(list(frames.glob("frame_*.png")))
    marks.append(((count - 1) / args.fps, "closed"))
    assemble(frames, out, args.fps, min(480, args.width),
             [min(count, round(t * args.fps) + 1) for t, _ in marks], [l for _, l in marks])
    print(f"make_preview: {count} frames -> explode-loop.gif and explode-strip.jpg")


if __name__ == "__main__":
    main()
