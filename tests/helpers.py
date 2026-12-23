"""Paths and imports shared by the tests."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SWITCHING = ROOT / "power" / "switching"
AP61300 = SWITCHING / "AP61300Z6-7"
MAX20408 = SWITCHING / "MAX20408AFOE"
LINEAR = ROOT / "power" / "linear"
TPS51200 = LINEAR / "TPS51200DRC"
LDOS = [LINEAR / name for name in ("LM1117", "LM3480", "TLV1117", "TLV767", "TPS7A20", "TPS7A47")]
ARTIX7 = ROOT / "fpga" / "xilinx" / "artix7"
DDR3 = ROOT / "memory" / "dram" / "ddr3_x8"

for folder in (ROOT / "common", SWITCHING, AP61300, MAX20408, LINEAR, TPS51200, *LDOS, ARTIX7, DDR3):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
