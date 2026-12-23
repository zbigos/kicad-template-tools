"""Paths and imports shared by the tests."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SWITCHING = ROOT / "power" / "switching"
AP61300 = SWITCHING / "AP61300Z6-7"
MAX20408 = SWITCHING / "MAX20408AFOE"
TPS51200 = ROOT / "power" / "linear" / "TPS51200DRC"
ARTIX7 = ROOT / "fpga" / "xilinx" / "artix7"
ARTIX7_DDR3 = ROOT / "fpga" / "xilinx" / "artix7_ddr3"
DDR3 = ROOT / "memory" / "dram" / "ddr3_x8"

for folder in (ROOT / "common", SWITCHING, AP61300, MAX20408, TPS51200, ARTIX7, ARTIX7_DDR3, DDR3):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
