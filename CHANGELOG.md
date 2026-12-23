# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/).

## [1.0.0] - 2026-12-22

### Added

- Assembly analyser on compound box proxies: blocking table, disassembly order, axis-aligned removal directions, screw-style groups and nested sub-assemblies, interference and interlock reporting.
- Minimal-travel distance solver with a gap that can be sized from camera elevation.
- Stagger scheduler with monotonic easings and a continuous collision check, plus `check_plan.py` for edited plans.
- Exact perspective framing for still and moving cameras, smoothed across a loop point, and ray-cast visibility scoring of camera angles.
- Blender scripts to extract a parts file from a .blend and to key, frame and render the plan.
- Three example tiers, including a procedural 14-part device and a looping explode and reassemble render.
- Reference documents, shot brief, configuration preset, parts schema and tests.
