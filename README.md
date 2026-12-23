<p align="center">
  <img src="assets/banner.svg" alt="Exploded View Animation: Take a product apart on screen, and put it back together" width="100%">
</p>

# Exploded View Animation

> With this skill installed, Claude can work out how a product comes apart, animate the separation and reassembly in Blender without parts passing through each other, and keep every component in frame.

[![Validate](https://github.com/cbevss/claude-exploded-view-animation/actions/workflows/validate.yml/badge.svg)](https://github.com/cbevss/claude-exploded-view-animation/actions/workflows/validate.yml)
[![Release](https://img.shields.io/github/v/release/cbevss/claude-exploded-view-animation?sort=semver)](https://github.com/cbevss/claude-exploded-view-animation/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-compatible-informational)](https://agentskills.io)
[![Claude Code](https://img.shields.io/badge/Claude%20Code-skill-8A63D2)](https://code.claude.com/docs/en/skills)

Scaling parts away from the centre is the quick way to fake an exploded view, and it pushes screws through boards. This skill derives order and direction from what blocks what, solves the shortest travel that keeps parts apart, staggers the motion so that it cannot collide, and checks the camera against the whole travel.

It is for anyone who has a product model, or only its part dimensions, and needs a teardown or assembly shot that an engineer will not object to.

![The device open: cover glass, display panel, four screws, board with chips and camera, battery, speaker, shell and side button, all separated](assets/previews/exploded-open.jpg)

Frame 55 of the intermediate example, converted to JPEG, produced by `examples/intermediate/build_device.py` and `scripts/blender_animate.py` with Blender 5.3.1, Cycles CPU, 64 samples.

## What it does

- Analyses parts described by compound box proxies: who blocks whom, removal order, removal axis, interference and interlock reports.
- Handles identical fastener groups and nested sub-assemblies that separate first and open afterwards.
- Solves minimal travel distances, with a gap you can size from the camera elevation.
- Schedules staggered motion and tests it continuously for collisions.
- Extracts parts from a .blend, keys the explosion and reassembly, and renders.
- Fits a still or moving camera exactly to the parts, and scores how much of each part an angle shows.

## Use cases

- A product launch film that opens a device to show the battery or the camera module.
- Assembly or service stills for documentation, one per wave of removal.
- Checking early that a 9:16 or 16:9 frame can hold the exploded product at all.
- A looping explainer for a product page.
- Planning an exploded view from supplier dimensions before the models arrive.

## Install

Requires [Claude Code](https://code.claude.com/docs/en/setup). The commands use the [`skills` CLI](https://github.com/vercel-labs/skills), which needs Node.js 22.20 or newer.

Every project on this machine:

```bash
npx skills add cbevss/claude-exploded-view-animation --agent claude-code --global --yes
```

One project (run in the project root):

```bash
npx skills add cbevss/claude-exploded-view-animation --agent claude-code --yes
```

Without Node.js, clone the repository into your skills folder under the skill's name:

```bash
git clone https://github.com/cbevss/claude-exploded-view-animation.git ~/.claude/skills/exploded-view-animation
```

On Windows PowerShell use `git clone https://github.com/cbevss/claude-exploded-view-animation.git "$HOME\.claude\skills\exploded-view-animation"`. For a single project, clone into `.claude/skills/exploded-view-animation` inside it.

Start a new Claude Code session, or run `/reload-skills`, then type `/exploded-view-animation`.

To update: `npx skills update exploded-view-animation --global`. To remove: `npx skills remove exploded-view-animation --global --agent claude-code`.

To install the whole collection, see [Cinematic Production Director](https://github.com/cbevss/claude-cinematic-production-director).

## Use

Claude loads the skill when a request is about exploding, disassembling or reassembling a product, or call it with `/exploded-view-animation`.

```text
Make an exploded view of the model in speaker.blend and show me the removal order before rendering.
My parts pass through each other halfway through the explode animation. Find out why.
Keyframe a 6 second explode and reassemble loop for this wearable, keeping everything in frame at 1080x1350.
The screws end up miles above everything else. Is that right, and how do I tighten it?
Which camera angle shows the battery and the board best when the device is open?
Here are the part dimensions as a table. Plan the disassembly order without Blender.
Make the mainboard come out as one module and then open into its components.
```

## Example output

`examples/advanced/make_preview.py` builds a fictional 14-part device and renders a 5 second explode, hold and reassemble loop.

![Looping animation of the device opening into layers and closing again](assets/previews/explode-loop.gif)

40 frames at 8 fps, rendered at 480x480 with 32 samples in Blender 5.3.1, assembled with Pillow by the same script.

![Six frames from assembled through staggered opening to closed, with frame numbers and times](assets/previews/explode-strip.jpg)

The plan behind it:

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

Travel is in metres. The button leaves sideways because the wall above its slot holds it. The closest any part comes to the frame edge over the shot is 0.08 of the frame, the requested margin.

## Compatibility

| Item | Status |
|---|---|
| Blender 5.3.1, Windows 11, Cycles CPU | Tested |
| Python 3.13.5 planning, checking and framing scripts | Tested |
| Blender 4.2 LTS and 4.4 to 5.2 | Documented, not tested |
| Linux | Documented, not tested |
| macOS, EEVEE, orthographic cameras | Conceptual |

Details in [references/compatibility.md](references/compatibility.md).

## Requirements

To use the guidance: Claude Code.

To run the scripts:

- Python 3.10 or newer for planning, checking and framing; no third-party packages.
- Blender 4.2 LTS or newer for extraction, animation and rendering (5.3.1 tested).
- Pillow, only for `examples/advanced/make_preview.py`.

## Repository structure

```text
SKILL.md                         the working manual Claude reads
references/                      maths, workflows, advanced techniques, QC, troubleshooting, sources
scripts/explode_core.py          boxes, blocking analysis, order, distances
scripts/explode_motion.py        easing, stagger, timeline, continuous collision check
scripts/explode_framing.py       camera fit and visibility
scripts/plan_explode.py          parts JSON to plan JSON
scripts/check_plan.py            re-check an edited plan
scripts/fit_camera.py            framing distance and angle ranking
scripts/blender_extract.py       .blend to parts JSON
scripts/blender_animate.py       keys, camera, render
scripts/validate.py              repository validator
examples/basic/                  hand-written parts file, no Blender
examples/intermediate/           14-part device with proxies and sub-assemblies
examples/advanced/               full loop and preview assembly
templates/                       shot brief, configuration, parts schema
tests/                           pytest suite
```

## Testing and validation

The tests cover known-answer distances and order, box subtraction, interlock and interference reporting, easing and stagger values, detection of a crossing that happens between frames, the camera fit against its own projection, continuity of the camera across a loop, visibility, command exit codes, template and code agreement, and the example device plan. One test runs Blender: it builds the device, extracts it, plans it, and compares evaluated object positions (including a part under a rotated, scaled parent, a part enlarged by a modifier and proxies hidden in the viewport) and projected frame margins with the pure-Python maths.

```bash
python -m pip install -r tests/requirements.txt
python scripts/validate.py
python -m pytest tests -q
```

The Blender test needs `blender` on PATH, or `BLENDER` set to the executable; otherwise it is skipped. CI runs the validator and the tests on Ubuntu without Blender.

Local result on Windows 11 with Python 3.13.5 and Blender 5.3.1: the validator reports 0 errors and 0 warnings; with Blender 61 tests passed, and without it 60 passed and 1 skipped.

Not tested: any Blender other than 5.3.1, Linux or macOS runs of the Blender scripts, render sizes above 960x540, and imported CAD or glTF models.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `INTERFERENCE` on a shell or tray | Give the concave part several proxy boxes |
| `INTERLOCKED` | Read the listed blockers; add a sub-assembly, direction or `axis` override |
| Exploded product is tiny in frame | Lower `reveal` or the elevation, or use a taller frame |
| `WARNING proxies of x do not match` | The proxy boxes are in the wrong space or scale; `explode_boxes` is object-local |
| `parented to other moving parts` | Clear the parent keeping transform; group with `explode_assembly` |
| Blender exits 0 after a Python error | Add `--python-exit-code 1` |

More in [references/troubleshooting.md](references/troubleshooting.md).

## FAQ

**Do I have to make proxies?** Only for concave or drilled parts. Solid parts use their bounding boxes.

**Can it read a STEP file?** No. Bring it into Blender first, or write the parts JSON from your CAD tool.

**Does it unscrew screws?** It lifts them. Add the rotation afterwards, as described in `references/advanced-techniques.md`.

**Is the order guaranteed to be how the product is serviced?** No. It is consistent with the boxes you give it. Have someone who knows the product confirm it.

**Can I use my own camera?** Yes, with `--no-camera`; framing is then your responsibility.

## Known limitations

- Geometry is approximated by axis-aligned boxes. Rotated or curved parts need more boxes and still are approximate.
- Removal is a straight pull along an axis. Twists, hinges and multi-step extraction are hand work.
- Containers are not split automatically.
- Only mesh objects move. Curves, text and objects hidden from render are left out and listed.
- The collision check covers translation only.
- Blocking analysis compares every pair of boxes; models with thousands of boxes will be slow. Group small parts.
- The visibility score measures occlusion, not whether a part is large enough to read.

## Related skills

- [mechanical-animation](https://github.com/cbevss/claude-mechanical-animation): gears, springs, linkages and actuation.
- [blender-camera-rigging](https://github.com/cbevss/claude-blender-camera-rigging): constraint-based camera rigs.
- [cinematic-camera-movement](https://github.com/cbevss/claude-cinematic-camera-movement): choosing camera moves.
- [product-visualisation](https://github.com/cbevss/claude-product-visualisation): model import and hero product shots.
- [blender-procedural-modelling](https://github.com/cbevss/claude-blender-procedural-modelling): building the parts.
- [destruction-simulation](https://github.com/cbevss/claude-destruction-simulation): fracture and breakage.

The whole collection: [Cinematic Production Director](https://github.com/cbevss/claude-cinematic-production-director).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Reports of models that the analyser orders wrongly, with their parts JSON, are especially useful.

If this skill saves you time, a star helps other people find it.

## License

[MIT](LICENSE). The repository bundles no third-party assets; the example product is generated by code.
