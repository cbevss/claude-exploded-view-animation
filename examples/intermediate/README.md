# Intermediate: a modelled device with proxies

A fictional handheld device of 14 parts: a shell with screw bosses and a button slot, battery, speaker, drilled board with processor, memory and camera module, four screws, side button, display panel and cover glass. It demonstrates compound proxies, a screw group, two sub-assemblies, a second removal axis and a gap sized from the camera elevation.

Run from this folder. `blender` must start Blender 4.2 LTS or later.

```bash
blender -b --factory-startup -t 4 --python-exit-code 1 --python build_device.py -- --out out/device.blend
blender -b out/device.blend -t 4 --python-exit-code 1 --python ../../scripts/blender_extract.py -- --out out/parts.json
python ../../scripts/plan_explode.py out/parts.json --config config.json --out out/plan.json --report
python ../../scripts/fit_camera.py out/parts.json out/plan.json --search
blender -b out/device.blend -t 4 --python-exit-code 1 --python ../../scripts/blender_animate.py -- --plan out/plan.json --azimuth 45 --elevation 20 --render out/stills --samples 64 --frames key --save out/animated.blend
```

Without Blender, `python device_spec.py out/parts.json` writes the same proxies, so planning can be tried alone.

`--frames key` writes frames 1 (assembled), 55 (fully open) and 120 (last). Expected plan:

```text
unit              level wave dir     travel   start    ends  after
display               0    0 +Z      0.1952    0.00    0.85  -
button                0    0 +X     0.03519    0.00    0.85  -
screws                0    1 +Z     0.09031    0.38    1.23  display
battery               0    1 +Z     0.03919    0.38    1.23  display
speaker               0    1 +Z     0.03919    0.38    1.23  display
mainboard             0    2 +Z     0.03719    0.77    1.62  display, screws
panel                 1    0 -Z     0.05343    1.15    2.00  -
camera_module         1    0 +Z     0.01503    1.15    2.00  -
memory                1    0 +Z     0.01503    1.15    2.00  -
processor             1    0 +Z     0.01503    1.15    2.00  -
OK
```

The button leaves sideways because the wall above its slot blocks it. `panel` opens downwards from the cover glass, which is the anchor of the display.

Two settings were chosen by measurement. With `reveal` 0.36 and no extra air around the panel, `fit_camera.py` at azimuth 42, elevation 20 reported the screws 0.43 visible: they sat under the raised display. `reveal` 0.5 in `config.json` and `gap_scale` 1.6 on the panel give a worst unit of 0.95, at the price of a taller arrangement (extent x1.65).

Status: Tested with Blender 5.3.1 and Python 3.13.5 on Windows 11.
