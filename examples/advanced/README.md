# Advanced: explode, hold and reassemble as one shot

`make_preview.py` runs the whole chain on the intermediate device: build, extract, plan, key 40 frames (5 s at 8 fps) with a camera that breathes with the exploded extent, render square on the CPU and assemble a looping GIF and a labelled frame strip.

```bash
python make_preview.py --blender blender --out out
```

Pillow is required for the assembly step. `--blender` accepts a multi-word command. For a delivery render use `--fps 25 --width 1080 --height 1080 --samples 128` and encode the frames with FFmpeg:

```bash
ffmpeg -framerate 25 -i out/frames/frame_%04d.png -c:v libx264 -crf 18 -pix_fmt yuv420p out/explode.mp4
```

The encode command was run on the 8 fps frames with FFmpeg 9.1. The delivery-size render was not run here.

Expected: `out/explode-loop.gif`, `out/explode-strip.jpg` and `out/report.json`, whose `min_edge_margin` is 0.08 to four decimals. A tall stack fills a square frame better than 16:9, which is why this example is not landscape. The camera is smoothed across the loop point.

Status: Tested at 480x480, 8 fps, 32 samples with Blender 5.3.1, Pillow and Python 3.13.5 on Windows 11.
