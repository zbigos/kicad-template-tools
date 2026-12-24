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
FILTER = ROOT / "power" / "filter" / "passive"
ARTIX7 = ROOT / "fpga" / "xilinx" / "artix7"
ARTIX7_IO = ROOT / "fpga" / "xilinx" / "artix7_io"
DDR3 = ROOT / "memory" / "dram" / "ddr3_x8"
CRYSTAL = ROOT / "clock" / "crystal" / "ABM"
OSCILLATOR = ROOT / "clock" / "oscillator"
DIFFERENTIAL = ROOT / "clock" / "conversion" / "Differential"
LVCMOS = ROOT / "clock" / "conversion" / "LVCMOS"
CMOS = OSCILLATOR / "CMOS"
CLEARCLOCK = OSCILLATOR / "ClearClock"
ADS1299 = ROOT / "analog" / "adc" / "ADS1299"
LMK1C = ROOT / "clock" / "buffer" / "LMK1C110x"
QSPI_FLASH = ROOT / "memory" / "flash" / "qspi_flash"
SFP = ROOT / "connector" / "optical" / "sfp"
RASPBERRY_PI = ROOT / "mcu" / "raspberry-pi"
RP2040, RP2350 = RASPBERRY_PI / "rp2040", RASPBERRY_PI / "rp2350"

for folder in (ROOT / "common", SWITCHING, AP61300, MAX20408, TPS51200, LINEAR, *NEGATIVE, FILTER, ARTIX7, ARTIX7_IO,
               DDR3, QSPI_FLASH, SFP, RASPBERRY_PI, RP2040, RP2350, ROOT / "clock", CRYSTAL, CMOS, CLEARCLOCK,
               DIFFERENTIAL, LVCMOS, ADS1299, LMK1C):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
