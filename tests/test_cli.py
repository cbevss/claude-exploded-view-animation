"""Command line behaviour, templates, the example product and (when present) Blender."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
BASIC = ROOT / "examples" / "basic" / "parts.json"
INTERMEDIATE = ROOT / "examples" / "intermediate"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(INTERMEDIATE))
import device_spec  # noqa: E402
import explode_core as core  # noqa: E402
import explode_motion as motion  # noqa: E402
import plan_explode  # noqa: E402


def run(script, *args):
    return subprocess.run([sys.executable, str(script), *map(str, args)], capture_output=True, text=True)


@pytest.mark.parametrize("script", sorted(SCRIPTS.glob("*.py")) + [INTERMEDIATE / "build_device.py",
                                                                    ROOT / "examples" / "advanced" / "make_preview.py"],
                         ids=lambda p: p.name)
def test_help_exits_zero(script):
    if script.name in ("validate.py",) or not script.name.startswith("explode_"):
        done = run(script, "--help")
        assert done.returncode == 0, done.stderr
    else:  # library modules import cleanly
        assert subprocess.run([sys.executable, "-c", f"import {script.stem}"], cwd=SCRIPTS).returncode == 0


def test_basic_example_round_trip(tmp_path):
    plan = tmp_path / "plan.json"
    assert run(SCRIPTS / "plan_explode.py", BASIC, "--out", plan).returncode == 0
    data = json.loads(plan.read_text(encoding="utf-8"))
    assert data["ok"] and [m["unit"] for m in data["moves"]] == ["screws", "lid", "cell"]
    assert run(SCRIPTS / "check_plan.py", BASIC, plan).returncode == 0
    assert run(SCRIPTS / "fit_camera.py", BASIC, plan, "--min-visible", "0.5").returncode == 0
    assert run(SCRIPTS / "fit_camera.py", BASIC, plan, "--min-visible", "1.01").returncode == 2


def test_hand_edited_plan_is_caught(tmp_path):
    plan = tmp_path / "plan.json"
    run(SCRIPTS / "plan_explode.py", BASIC, "--out", plan)
    data = json.loads(plan.read_text(encoding="utf-8"))
    next(m for m in data["moves"] if m["unit"] == "cell")["vector"] = [0, 0, 60]
    plan.write_text(json.dumps(data), encoding="utf-8")
    assert run(SCRIPTS / "check_plan.py", BASIC, plan).returncode == 2


def test_move_past_the_end_is_caught(tmp_path):
    plan = tmp_path / "plan.json"
    run(SCRIPTS / "plan_explode.py", BASIC, "--out", plan)
    data = json.loads(plan.read_text(encoding="utf-8"))
    next(m for m in data["moves"] if m["unit"] == "cell")["start"] += 0.5
    plan.write_text(json.dumps(data), encoding="utf-8")
    done = run(SCRIPTS / "check_plan.py", BASIC, plan)
    assert done.returncode == 2 and "LATE cell" in done.stdout


def test_slide_then_lift_as_two_moves_is_clean(tmp_path):
    parts, plan = tmp_path / "parts.json", tmp_path / "plan.json"
    parts.write_text(json.dumps({"parts": [
        {"name": "base", "anchor": True, "boxes": [[0, 0, 0, 10, 10, 1], [0, 0, 1, 1, 10, 3], [1, 0, 2, 3, 10, 3]]},
        {"name": "tongue", "axis": "+X", "boxes": [[1, 2, 1, 6, 8, 2]]}]}), encoding="utf-8")
    assert run(SCRIPTS / "plan_explode.py", parts, "--out", plan).returncode == 0
    data = json.loads(plan.read_text(encoding="utf-8"))
    move = data["moves"][0]
    data["moves"] = [dict(move, vector=[3, 0, 0], start=0.0, duration=1.0),
                     dict(move, vector=[0, 0, 5], start=1.0, duration=1.0)]
    plan.write_text(json.dumps(data), encoding="utf-8")
    assert run(SCRIPTS / "check_plan.py", parts, plan).returncode == 0
    data["moves"][1]["start"] = 0.0
    plan.write_text(json.dumps(data), encoding="utf-8")
    assert run(SCRIPTS / "check_plan.py", parts, plan).returncode == 2


def test_axes_config_steers_a_sub_assembly():
    config = dict(plan_explode.DEFAULTS, axes={"display": "-Y"})
    plan = plan_explode.build_plan(device_spec.document(), config)
    assert next(m for m in plan["moves"] if m["unit"] == "display")["direction"] == "-Y"
    with pytest.raises(core.PlanError):
        plan_explode.build_plan(device_spec.document(), dict(config, axes={"nope": "+Z"}))


def test_exit_codes(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{", encoding="utf-8")
    assert run(SCRIPTS / "plan_explode.py", bad).returncode == 1
    bad.write_text(json.dumps({"parts": [{"name": "a", "boxes": [[0, 0, 0, 4, 4, 4]]},
                                         {"name": "b", "boxes": [[1, 1, 1, 2, 2, 2]]}]}), encoding="utf-8")
    done = run(SCRIPTS / "plan_explode.py", bad, "--report")
    assert done.returncode == 2 and "INTERFERENCE" in done.stdout


def test_templates_match_the_code():
    config = json.loads((ROOT / "templates" / "explode-config.json").read_text(encoding="utf-8"))
    config.pop("$comment")
    assert config == plan_explode.DEFAULTS
    schema = json.loads((ROOT / "templates" / "parts.schema.json").read_text(encoding="utf-8"))
    allowed = set(schema["properties"]["parts"]["items"]["properties"])
    for document in (json.loads(BASIC.read_text(encoding="utf-8")), device_spec.document()):
        for item in document["parts"]:
            assert set(item) <= allowed


@pytest.fixture(scope="module")
def device_plan():
    config = plan_explode.load_config(str(INTERMEDIATE / "config.json"), {})
    return device_spec.document(), plan_explode.build_plan(device_spec.document(), config)


def test_device_plan(device_plan):
    document, plan = device_plan
    assert plan["ok"] and not plan["collisions"]
    moves = {m["unit"]: m for m in plan["moves"]}
    assert moves["display"]["wave"] == 0
    assert moves["screws"]["after"] == ["display"]
    assert set(moves["mainboard"]["after"]) == {"display", "screws"}
    assert moves["button"]["direction"] == "+X"
    assert moves["panel"]["direction"] == "-Z"
    parts = core.load_parts(document)
    final = {p["name"]: [core.shift(b, plan["part_offsets"][p["name"]]) for b in p["boxes"]] for p in parts}
    names = sorted(final)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            assert max(core.penetration(x, y) for x in final[a] for y in final[b]) <= plan["tolerance"]


def test_device_without_proxies_is_refused():
    document = device_spec.document()
    for item in document["parts"]:
        item["boxes"] = [list(core.hull(tuple(b) for b in item["boxes"]))]
    plan = plan_explode.build_plan(document, dict(plan_explode.DEFAULTS))
    assert not plan["ok"] and plan["interferences"]


BLENDER = os.environ.get("BLENDER") or shutil.which("blender")
WRAPPER = os.environ.get("BLENDER_WRAPPER")  # optional Python script that launches Blender
LAUNCH = [sys.executable, WRAPPER] if WRAPPER else [BLENDER] if BLENDER else None


@pytest.mark.skipif(LAUNCH is None, reason="Blender not found (set BLENDER or put it on PATH)")
def test_blender_round_trip(tmp_path):
    def blender(*args):
        done = subprocess.run([*LAUNCH, "-b", "-t", "4", *map(str, args)], capture_output=True, text=True,
                              timeout=3000)
        assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-3000:]
    blend, parts, plan, report = (tmp_path / n for n in ("d.blend", "parts.json", "plan.json", "report.json"))
    blender("--factory-startup", "--python-exit-code", "1", "--python", INTERMEDIATE / "build_device.py",
            "--", "--out", blend)
    blender(blend, "--python-exit-code", "1", "--python", SCRIPTS / "blender_extract.py", "--", "--out", parts)
    assert run(SCRIPTS / "plan_explode.py", parts, "--config", INTERMEDIATE / "config.json",
               "--out", plan).returncode == 0
    blender(blend, "--python-exit-code", "1", "--python", ROOT / "tests" / "blender_checks.py",
            "--", "--plan", plan, "--report", report)
    result = json.loads(report.read_text(encoding="utf-8"))
    assert result["max_position_error"] < 2e-6
    assert result["min_edge_margin"] >= 0.08 - 1e-4
    assert result["portrait_edge_margin"] == pytest.approx(0.08, abs=1e-3)  # touches the margin: exact fit
    assert result["parented_error"] < 2e-6
    assert result["modifier_counted"]
    assert result["hidden_proxy_error"] < 1e-3 and result["cutter_left_out"]
    assert result["ntsc"] == pytest.approx(29.97, abs=1e-4)
