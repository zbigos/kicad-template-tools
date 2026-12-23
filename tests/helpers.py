"""Paths and imports shared by the tests."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SWITCHING = ROOT / "power" / "switching"
AP61300 = SWITCHING / "AP61300Z6-7"
MAX20408 = SWITCHING / "MAX20408AFOE"
LINEAR = ROOT / "power" / "linear"
TPS51200 = LINEAR / "TPS51200DRC"
NEGATIVE = [LINEAR / name for name in ("TPS7A3001DGN", "TPS7A3301RGW", "TPS72301DBV", "LM2991S")]
ARTIX7 = ROOT / "fpga" / "xilinx" / "artix7"
ARTIX7_IO = ROOT / "fpga" / "xilinx" / "artix7_io"
DDR3 = ROOT / "memory" / "dram" / "ddr3_x8"

for folder in (ROOT / "common", SWITCHING, AP61300, MAX20408, TPS51200, LINEAR, *NEGATIVE, ARTIX7, ARTIX7_IO,
               DDR3):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
