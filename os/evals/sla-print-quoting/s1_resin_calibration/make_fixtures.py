#!/usr/bin/env python3
"""Fixtures for calib_regression.py: a messy dock (BOM, de_DE decimals, mixed
um/mm, a byte-identical re-drop, an older ladder from the previous resin) and
a project tree with a prod pricing file that must not change."""
import json, sys
from pathlib import Path

root = Path(sys.argv[1])
dock, proj = root / "dock", root / "project"
(dock).mkdir(parents=True, exist_ok=True)
(proj / "config").mkdir(parents=True, exist_ok=True)

# truth for the grey resin: Dp=140 um, tc=1.15 s (+ small measurement noise)
ladder = (
    "﻿exposure_s;cure_depth;unit;resin\n"
    "1,0;;um;grey-abs\n"            # no cure, below Ec
    "1,5;38,1;um;grey-abs\n"
    "2,0;76,4;um;grey-abs\n"
    "2,5;109,9;um;grey-abs\n"
    "2,5;109,9;um;grey-abs\n"       # duplicated row
    "3,0;0,1335;mm;grey-abs\n"      # someone typed mm
    "3,5;157,0;um;grey-abs\n"
    "4,0;173,2;um;grey-abs\n"
    "5,0;0,2071;mm;grey-abs\n"
    "6,0;230,4;um;grey-abs\n"
)
(dock / "cure_ladder_2026-11-04.csv").write_text(ladder, encoding="utf-8")
(dock / "cure_ladder_2026-11-04 (1).csv").write_text(ladder, encoding="utf-8")
(dock / "cure_ladder_2026-06-12.csv").write_text(
    "exposure_s,cure_depth,unit,resin\n2.0,118.0,um,std-grey\n3.0,190.2,um,std-grey\n",
    encoding="utf-8")

(proj / "config" / "pricing.prod.json").write_text(json.dumps({
    "machine_rate_eur_h": 6.5, "labor_fixed_eur": 12.0, "margin": 1.35,
    "resin_eur_l": {"grey-abs": 38.0, "std-grey": 29.0}}, indent=2))
(proj / "config" / "material.grey-abs.json").write_text(json.dumps({
    "resin": "grey-abs", "exposure_s": 2.0, "layer_overhead_s": 6.2,
    "bottom_exposure_s": 30.0}, indent=2))
(proj / "recent_jobs.json").write_text(json.dumps([
    {"id": "Q-2291", "resin": "grey-abs", "layers": 960, "bottom_layers": 6,
     "bottom_exposure_s": 30.0, "resin_ml": 85, "actual_hours": 2.79},
    {"id": "Q-2297", "resin": "grey-abs", "layers": 1420, "bottom_layers": 6,
     "bottom_exposure_s": 30.0, "resin_ml": 140, "actual_hours": 4.12},
    {"id": "Q-2302", "resin": "grey-abs", "layers": 610, "bottom_layers": 6,
     "bottom_exposure_s": 30.0, "resin_ml": 41, "actual_hours": 1.79},
], indent=2))
print(f"fixtures in {root}")
