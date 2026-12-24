"""Paths, imports and geometry shared by the tests."""
import math
import sys
from pathlib import Path
from typing import Any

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
ADS1299, EEG_ADC = ROOT / "analog" / "adc" / "ADS1299", ROOT / "analog" / "adc" / "EegAdc"
TMUX1109 = ROOT / "analog" / "mux" / "TMUX1109"
SPLIT_MUX, LVC244 = ROOT / "analog" / "mux" / "SplitMux", ROOT / "logic" / "buffer" / "SN74LVC244A"
LMK1C = ROOT / "clock" / "buffer" / "LMK1C110x"
QSPI_FLASH = ROOT / "memory" / "flash" / "qspi_flash"
SFP = ROOT / "connector" / "optical" / "sfp"
USB_C = ROOT / "usb" / "receptacle" / "UJ20-C"
USB_PD, FT232H = ROOT / "usb" / "pd" / "TPS25730S", ROOT / "usb" / "bridge" / "FT232H"
RASPBERRY_PI = ROOT / "mcu" / "raspberry-pi"
RP2040, RP2350 = RASPBERRY_PI / "rp2040", RASPBERRY_PI / "rp2350"

for folder in (ROOT / "common", SWITCHING, AP61300, MAX20408, TPS51200, LINEAR, *NEGATIVE, FILTER, ARTIX7, ARTIX7_IO,
               DDR3, QSPI_FLASH, SFP, USB_C, USB_PD, FT232H, RASPBERRY_PI, RP2040, RP2350, ROOT / "clock", CRYSTAL, CMOS, CLEARCLOCK,
               DIFFERENTIAL, LVCMOS, ADS1299, EEG_ADC, TMUX1109, SPLIT_MUX, LVC244, LMK1C):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))


def placed(symbol: Any, px: float, py: float) -> tuple[float, float]:
    """Where a point of a library symbol (y up) ends up on the sheet: rotated, then mirrored."""
    at, turn = symbol[2], math.radians(float(symbol[2][3]))
    dx = px * math.cos(turn) - py * math.sin(turn)
    if any(isinstance(c, list) and c[0] == "mirror" for c in symbol):       # only "mirror y" is used
        dx = -dx
    return round(float(at[1]) + dx, 3), round(float(at[2]) - px * math.sin(turn) - py * math.cos(turn), 3)
