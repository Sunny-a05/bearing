#!/usr/bin/env python3
"""Legacy-profile fixtures: clean UTF-8, Notepad UTF-16 with CRLF, a cp1252
file, ms-vs-s exposure units, an ambiguous value, a conflicting duplicate key,
a renamed binary slice file, and a hand-edited output that must survive."""
import json, os, sys
from pathlib import Path

root = Path(sys.argv[1]); leg = root / "profiles/legacy"; out = root / "src/calibration/profiles"
leg.mkdir(parents=True, exist_ok=True); out.mkdir(parents=True, exist_ok=True)

(leg / "shop_a_6k.cfg").write_text(
    "[machine]\nmachineName = Shop A 6K\nresolutionX = 5760\nresolutionY = 3600\n"
    "machineX = 198.15\nmachineY = 123.84\nmachineZ = 200\n[print]\nlayerHeight = 0.05\n"
    "normalExposureTime_ms = 2300\nbottomExposureTime_ms = 32000\nbottomLayerCount = 6\n"
    "liftHeight = 6\nliftSpeed = 90\nantiAliasing = 4 ; vendor-specific, kept under legacy_unmapped\n",
    encoding="utf-8")
(leg / "lab_mini_4k.cfg").write_bytes(("machineName=Lab Mini 4K\r\nresolutionX=3840\r\nresolutionY=2400\r\n"
    "machineX=134.4\r\nmachineY=84\r\nmachineZ=130\r\nlayerHeight=50\r\nnormalExposureTime=2.2\r\n"
    "bottomExposureTime=35\r\nbottomLayerCount=5\r\n").encode("utf-16"))          # Notepad: BOM + CRLF
(leg / "bench_m3.cfg").write_bytes(("machineName=Bench M3\nresolutionX=4096\nresolutionY=2560\n"
    "machineX=143.36\nmachineY=89.6\nlayerHeight=50µm\nnormalExposureTime=2.5 s\n"
    "bottomExposureTime=40000\nbottomLayerCount=6\n").encode("cp1252"))          # 'µ' in cp1252
(leg / "old_shop_printer.cfg").write_text(
    "machineName=Old Shop Printer\nresolutionX=2560\nresolutionY=1440\nmachineX=120.96\n"
    "machineY=68.04\nlayerHeight=0.05\nnormalExposureTime=8\nbottomExposureTime=150\nbottomLayerCount=8\n")
(leg / "halo_8k.cfg").write_text(
    "machineName=Halo 8K\nresolutionX=7680\nresolutionY=4320\nmachineX=298.08\nmachineY=165.6\n"
    "layerHeight=0.05\nnormalExposureTime=2.2\nbottomExposureTime=30\nbottomLayerCount=6\n"
    "normalExposureTime=2.8\n")                                                    # conflicting dup
(leg / "mystery.cfg").write_bytes(b"\x86\x00\xfd\x12" + os.urandom(2048))         # renamed slice file

(out / "shop-a-6k.json").write_text(json.dumps({"schema": "printer-profile/1", "id": "shop-a-6k",
    "name": "Shop A 6K", "exposure_s": 2.1, "_note": "hand-tuned by Khan 2026-09"}, indent=2) + "\n")
print(f"fixtures in {root}")
