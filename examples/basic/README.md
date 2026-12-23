# Basic: plan a hand-written parts file

A small housing with a cell, a lid and two screws, written directly as boxes in millimetres. No Blender.

```bash
python ../../scripts/plan_explode.py parts.json --out out/plan.json --report
python ../../scripts/check_plan.py parts.json out/plan.json
python ../../scripts/fit_camera.py parts.json out/plan.json --search
```

Expected: the screws leave first, then the lid, then the cell, all along +Z, while `base` stays.

```text
unit              level wave dir     travel   start    ends  after
screws                0    0 +Z       34.85    0.00    1.11  -
lid                   0    1 +Z        25.9    0.44    1.56  screws
cell                  0    2 +Z       18.95    0.89    2.00  lid
OK
```

`check_plan.py` reports `0 collision(s) across 5 parts and 3 moves`. Note the base proxy: a floor and four walls, so the cell is seated in it without intersecting it.

Status: Tested with Python 3.13.5 on Windows 11.
