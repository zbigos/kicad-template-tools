"""Random options for every template. CHOICES has the values to try, FIXED the options that stay as they are.
An option that is in neither fails tests/test_overlap.py, so a new one can't be forgotten."""
import dataclasses
import random
from collections.abc import Iterator
from typing import Any

import helpers  # noqa: F401  (sets the import paths)

import ads1299_gen
import ap61300_gen
import ap63356_gen
import ap63356_inv_gen
import lmk1c_gen
import max20408_gen
import sic43x_gen
import sic45x_gen
import sic46x_gen
import sic466_gen
from abm_gen import Crystal
from artix7_gen import Supplies
from artix7_io_gen import Pins
from clearclock_gen import DiffClock
from cmos_gen import Clock
from ddr3_gen import Ddr3
from diffconv_gen import DiffConverter
from filter_gen import RailFilter
from ft232h_gen import Ft232h
from kicad_blocks import Block
import lm1117_gen
import lm3480_gen
import tlv767_gen
import tlv1117_gen
import tps7a20_gen
from lm2991_gen import Lm2991
from lvcmos_gen import FromLvcmos
from qspi_flash_gen import QspiFlash
from rp2040_gen import Rp2040
from rp2350_gen import Rp2350
from sfp_gen import SfpPorts
from tps51200_gen import Ldo
from tps723_gen import Tps723
from tps7a30_gen import Tps7a30
from tps7a33_gen import Tps7a33
from tmux1109_gen import InputMux
from tps25730_gen import SIGNALS, PdSink
from usb_c_gen import UsbC

Choices = dict[str, list[Any]]

U1, N1 = "GRM155R61C105KA12D", "GRM155R71C104KA88D"         # 1 uF and 100 nF
U22, U47 = "GRM21BR61A226ME44L", "GRM32ER70J476KE20L"       # 22 uF and 47 uF
KINDS = ["local", "hierarchical", "global"]
RAILS = [None, "+3V3", "+3V3_CLOCKS_ANALOG"]
SIGNAL = [None, "EN", "ENABLE_CLOCKS_156M25"]
NETS = ["A", "CLK", "CLK_156M25_FPGA_MGT"]
OHMS = [None, "10R", "49R9", "150R"]
CLASS = ["DIFF_100R", "DIFF_100R_CLOCKS", "none"]
REF = [1, 12, 101]
CASES = ["0402", "0603"]
CONVERSIONS: Choices = {"in_type": KINDS, "out_type": KINDS, "in_net": [f"IN_{n}" for n in NETS], "out_net": NETS,
                        "vcc_net": RAILS, "rc_case": CASES, "ref_r": REF, "ref_c": REF}
OSCILLATORS: Choices = {
    "vdd_net": RAILS, "input_caps": [[N1], [N1, U1], [N1, N1, U1, U1]], "en_signal": SIGNAL, "en_signal_type": KINDS,
    "out_net": [None, *NETS], "out_type": KINDS, "ref_x": REF, "ref_r": REF, "ref_c": REF}
C10, C10N, C47P = "GRM21BR61E106KA73L", "GRM155R71E103KA01D", "EEHZA1V470P"     # 10 uF, 10 nF and 47 uF polymer
NEGATIVE: Choices = {
    "vin": [-5.0, -9.0, -15.0], "vout": [-2.5, -3.3, -5.0, -12.0], "rtop": [None, "10k"], "rbot": [None, "10k"],
    "en_signal": SIGNAL, "en_signal_type": KINDS, "vin_net": [None, "-5V", "-15V_ANALOG_INPUT"],
    "vout_net": [None, "-3V3", "-3V3_ANALOG_SUPPLY"], "ref_u": REF, "ref_r": REF, "ref_c": REF}
CERAMIC: Choices = {
    **NEGATIVE, "input_caps": [[C10], [C10, C10]], "output_caps": [[C10], [C10] * 3], "nr_cap": [C10N, "none"],
    "ff_cap": [C10N, "none"]}
RASPBERRY_PI: Choices = {
    "gpio": [[], ["0-7=A"], ["0-3=SENSOR_BUS", "4-7=SPI:RX,CS,SCK,TX", "9=LED"]], "label": KINDS, "qspi_type": KINDS,
    "usb_type": KINDS, "name": ["RP", "MCU_MAIN"], "vdd_net": ["+3V3", "+3V3_CLOCKS_ANALOG"], "core_net": [None, "+1V1"],
    "run_tied": [False, True], "no_usb": [False, True], "no_swd_header": [False, True], "no_netclasses": [False, True],
    "vdd_caps": [[], [N1] * 14], "ref_u": REF, "ref_r": REF, "ref_c": REF, "ref_y": REF, "ref_j": REF}
LDO: Choices = {
    "vin": [5.0, 12.0], "vout": [1.8, 2.0, 3.3, 5.0], "iout": [None, 0.05, 0.3], "vin_net": [None, "+5V_ANALOG_INPUT"],
    "vout_net": [None, "+3V3_CLOCKS_ANALOG"], "ref_u": REF, "ref_c": REF}
ENABLE: Choices = {"en_signal": SIGNAL, "en_signal_type": KINDS}
DIVIDER: Choices = {"rtop": [None, "10k"], "rbot": [None, "10k"], "ref_r": REF}
BIG: Choices = {"input_caps": [[C10], [C10, C10]], "output_caps": [["EEEFN1V470P"], ["EEEFN1V470P"] * 3]}

# the options that the two 45..60 V microBUCK templates share
WIDE: Choices = {
    "vcin_r": ["0R", "10R"], "vcin_cap": ["GRM188R72A104KA35D"],
    "vout": [3.3, 5.0, 12.0], "iout": [2.0, 4.0], "vin": [24.0, 36.0], "fsw": [400, 500], "mode": ["ccm", "skip"],
    "inductor": ["IHLP5050EZEK4R7M01", "IHLP5050EZEK8R2M01"],
    "input_caps": [["GCM32DC72A475KE02L"] * n + ["GRM188R72A104KA35D"] for n in (1, 2, 4)],
    "output_caps": [["GRM32EC81C476KE15L"] * n for n in (2, 3, 6)], "rtop": [None], "rbot": [None, "10k"],
    "ff_cap": ["none", "GRM1555C1H150JA01D"], "en_signal": SIGNAL, "en_signal_type": KINDS, "pg_type": KINDS,
    "pg_net": [None, "+3V3", "+3V3_CLOCKS_ANALOG"], "pg_rail": [None, 3.3], "pg_r": ["100k", "10k"],
    "ss_cap": ["GCM155R71C333KA37D"], "vdd_cap": ["GRM155Z71A105KE01D"], "vdrv_cap": ["GRM188Z71C475KE21D"],
    "boot_r": [None, "1R"], "fsw_r": [None], "vin_net": RAILS, "vout_net": [None, "+1V0_CORE_SUPPLY"],
    "ref_u": REF, "ref_l": REF, "ref_c": REF, "ref_r": REF}

CHOICES: dict[type[Block], Choices] = {
    lm1117_gen.Ldo: {**LDO, **DIVIDER, **BIG, "package": ["DCY", "NDP", "KTT"]},
    tlv1117_gen.Ldo: {**LDO, **DIVIDER, **BIG, "package": ["DCY", "KVU", "KTT"]},
    lm3480_gen.Ldo: {**LDO, "package": ["DBZ"], "input_caps": [[U1], [U1, U1]], "output_caps": [[U1], [U1] * 3]},
    tlv767_gen.Ldo: {**LDO, **ENABLE, **DIVIDER, "package": ["DRV", "DGN"], "input_caps": [[U1], [U1, U1]],
                     "output_caps": [[U1], [U1] * 3]},
    tps7a20_gen.Ldo: {**LDO, **ENABLE, "package": ["DBV", "DQN", "YCK"], "input_caps": [[U1], [U1, U1]],
                      "output_caps": [[U1], [U1] * 3]},
    ap61300_gen.Buck: {
        "vout": [1.0, 1.8, 2.5, 3.3], "iout": [1.0, 2.0, 3.0], "vin": [5.0, 12.0],
        "input_caps": [[U22, N1], [U22, U22, N1]], "output_caps": [[U22, U22], [U22] * 3, [U22] * 5],
        "rtop": [None, "100k"], "rbot": [None, "100k"], "en_signal": SIGNAL, "en_signal_type": KINDS,
        "en_rtop": [None, "100k"], "en_rbot": [None, "100k"], "vin_net": RAILS, "vout_net": [None, "+1V0_CORE_SUPPLY"],
        "en_net": SIGNAL, "ref_u": REF, "ref_l": REF, "ref_c": REF, "ref_fb": REF, "ref_en": [42, 142]},
    ap63356_gen.Buck: {
        "mpn": list(ap63356_gen.MPNS),
        "vout": [1.8, 2.5, 3.3, 5.0], "iout": [1.0, 2.0, 3.0], "vin": [12.0, 24.0],
        "inductor": ["IHLP4040DZEK6R8M01", "IHLP4040DZEK4R7M01", "IHLP2525CZEK3R3M01"],
        "input_caps": [["GRM31CD71H106KE11L"], ["GRM31CD71H106KE11L"] * 2 + ["GRM155R71H104KE14D"]],
        "output_caps": [["GRM32ER71E226KE15L"] * n for n in (2, 3, 5)], "rtop": [None, "100k"], "rbot": [None, "10k"],
        "ff_cap": ["auto", "none", "GRM1555C1H150JA01D"], "r_comp": [None, "42.2k"], "c_comp": [None, "GRM155R71H152KA01D"],
        "c_comp_hf": [None, "GRM1555C1H150JA01D"], "vin_on": [None, 9.0, 10.0], "vin_off": [None, 8.0, 8.8],
        "en_rtop": [None, "84.5k"], "en_rbot": [None, "11.3k"], "en_signal": SIGNAL, "en_signal_type": KINDS,
        "pg_type": KINDS, "pg_net": [None, "+3V3", "+3V3_CLOCKS_ANALOG"], "pg_rail": [None, 3.3], "pg_r": ["100k", "10k"],
        "vin_net": RAILS, "vout_net": [None, "+1V0_CORE_SUPPLY"], "ref_u": REF, "ref_l": REF, "ref_c": REF, "ref_r": REF},
    ap63356_inv_gen.Inverter: {
        "mpn": list(ap63356_gen.MPNS), "vout": [-5.0, -3.3, -1.8], "iout": [0.1, 0.5, 1.0],
        "vin": [12.0, 16.0], "vin_tol": [0.05, 0.25],
        "inductor": ["IHLP2525CZEK100M5A", "IHLP4040DZEK6R8M01"],
        "input_caps": [["GRM31CD71H106KE11L"] * n for n in (1, 2, 3)],
        "bulk_caps": [["GRM31CD71H106KE11L"] * n for n in (1, 2)],
        "output_caps": [["GRM32ER71E226KE15L"] * n for n in (2, 3, 5)], "rtop": [None, "100k"],
        "rbot": [None, "10k"], "clamp": ["PMEG2010ER", "none"], "ff_cap": ["auto", "none", "GRM1555C1H150JA01D"],
        "vin_on": [None, 9.0, 10.0], "vin_off": [None, 4.0], "en_rtop": [None, "36.5k"], "en_rbot": [None, "4.7k"],
        "vin_net": RAILS, "vout_net": [None, "-5V0_ANALOG_SUPPLY"], "ref_u": REF, "ref_l": REF, "ref_c": REF,
        "ref_r": REF, "ref_d": REF},
    sic46x_gen.Buck: {**WIDE, "mpn": ["SiC461ED-T1-GE3", "SiC462ED-T1-GE3", "SiC471ED-T1-GE3", "SiC448ED-T1-GE3"],
                      "mode": ["ccm", "skip", "ultrasonic"], "ocp": [None, 8.0], "ilim_r": [None], "rx": [None, "10k"],
                      "cx": ["GCM155R72A182KA37D"], "cy": ["GCM155R72A222KA37D"], "rcomp": [None, "232k"],
                      "ccomp": [None, "GCM1555C2A471JE02D"], "crossover": [None, 40.0]},
    sic466_gen.Buck: {**WIDE, "mpn": ["SiC466ED-T1-GE3", "SiC467ED-T1-GE3", "SiC476ED-T1-GE3"],
                      "ilimit": [None, 75, 100]},
    sic45x_gen.Buck: {
        "mpn": ["SiC450ED-T1-GE3", "SiC453ED-T1-GE3", "SiC454ED-T1-GE3"], "vout": [1.0, 1.8, 3.3], "iout": [6.0, 10.0],
        "vin": [12.0], "fsw": [500, 600], "address": [16, 30], "inductor": ["IHLP4040DZEK1R0M01", "IHLP4040DZEKR36M01"],
        "input_caps": [["GCJ32EC71E226KE02L"] * n + ["GRM155R71H104KE14D"] for n in (1, 3, 4)],
        "output_caps": [["GRM32EC81C476KE15L"] * n for n in (4, 5, 6)], "vdd_cap": ["GRM155Z71A105KE01D"],
        "vin_cap": ["GRM155R71H104KE14D"], "pvcc_cap": ["GRM188Z71C475KE21D"], "boot_r": ["0R", "1R"], "en_rtop": ["100k"], "en_rbot": [None, "39k"],
        "en_signal": SIGNAL, "en_signal_type": KINDS, "bus": ["PMB", "PMBUS_AUX"],
        "bus_alias": ["PMBUS", ""], "bus_type": KINDS, "pg_type": KINDS, "pg_net": [None, "+3V3", "+3V3_CLOCKS_ANALOG"],
        "pg_rail": [None, 3.3], "pg_r": ["100k", "10k"], "ff_cap": ["none"], "vin_net": RAILS,
        "vout_net": [None, "+1V0_CORE_SUPPLY"], "ref_u": REF, "ref_l": REF, "ref_c": REF, "ref_r": REF},
    sic43x_gen.Buck: {
        "mpn": list(sic43x_gen.MPNS), "vout": [1.2, 3.3, 5.0], "iout": [3.0, 8.0], "vin": [12.0], "fsw": [500, 750],
        "mode": ["ccm", "skip"], "soft_start": [3, 6], "inductor": ["IHLP4040DZEK1R5M01", "IHLP5050EZEKR33M01"],
        "input_caps": [["GRM31CD71H106KE11L"] * n for n in (1, 3, 6)],
        "output_caps": [["GRM32ER71A476KE15L"] * n for n in (3, 4, 8)], "rtop": [None, "45.3k"], "rbot": [None, "10k"],
        "ff_cap": ["none", "GRM1555C1H150JA01D"], "en_signal": SIGNAL, "en_signal_type": KINDS, "pg_type": KINDS,
        "ilimit": [None, 78, 100], "vdd_cap": ["GRM155Z71A105KE01D"], "vdrv_cap": ["GRM188Z71C475KE21D"],
        "boot_r": [None, "1R"], "bias_volts": [5.0], "pg_r": ["100k", "10k"],
        "pg_net": [None, "+3V3", "+3V3_CLOCKS_ANALOG"], "pg_rail": [None, 3.3], "bias_net": ["+5V", "+5V0_BIAS_SUPPLY"],
        "vin_net": RAILS, "vout_net": [None, "+1V0_CORE_SUPPLY"], "ref_u": REF, "ref_l": REF, "ref_c": REF, "ref_r": REF},
    max20408_gen.Buck: {
        "vout": [0.85, 1.0, 1.8, 3.3], "iout": [3.0, 8.0], "vin": [5.0, 12.0],
        "input_caps": [[N1, "GRM21BR71A475KE51L"] * 2 + [U22] * 2, [N1, "GRM21BR71A475KE51L"] * 2 + [U22] * 4],
        "output_caps": [[U47] * 3, [U47] * 4, [U47] * 7], "rtop": [None, "10k"], "rbot": [None, "10k"],
        "en_cap": [N1, U1], "pg_net": [None, "+3V3", "+3V3_CLOCKS_ANALOG"], "pg_rail": [None, 3.3],
        "mode": ["fpwm", "skip"], "vin_net": RAILS, "vout_net": [None, "+1V0_CORE_SUPPLY"],
        "ref_u": REF, "ref_l": REF, "ref_c": REF, "ref_r": REF},
    Ldo: {
        "vddq": [1.2, 1.35, 1.5], "vldoin": [None, 1.5], "input_caps": [["GRM155R61A106ME11D"] * n for n in (1, 2, 4)],
        "output_caps": [["GRM155R61A106ME11D"] * n for n in (2, 3, 6)], "rtop": [None, "10k"], "rbot": [None, "10k"],
        "en_signal": SIGNAL, "en_signal_type": KINDS, "pg": [False, True], "pg_name": ["PG", "VTT_PGOOD_CHANNEL_0"],
        "pg_net": [None, "+1V8"], "pg_rail": [None, 1.8], "vddq_net": [None, "+1V35_DRAM_CH0"], "vin_net": RAILS,
        "vldoin_net": [None, "+1V5_LDOIN"], "vout_net": [None, "+0V675_VTT_CH0"], "refout_net": [None, "VREF_CH0"],
        "refout_type": ["power", *KINDS], "ref_u": REF, "ref_r": REF, "ref_c": REF},
    Ddr3: {
        "dq": [["0-7"], ["8-15"], ["0-7", "8-15"], ["0-7", "8-15", "16-23", "24-31"]],
        "channel": ["CH0", "DRAM_CHANNEL_1"], "address_bits": [15, 16], "bus_type": KINDS, "dq_type": KINDS,
        "bus_alias": ["DDR3", ""], "vdd": [1.35, 1.5], "vdd_net": [None, "+1V35_DRAM_CH0"],
        "vref_net": [None, "VREF_CH0"], "vdd_caps": [[U1], [U1] * 4 + [N1] * 8, [U1] * 6 + [N1] * 12],
        "vref_caps": [[N1], [N1, N1]], "ref_u": REF, "ref_r": REF, "ref_c": REF},
    Supplies: {
        "vcco": [["0,13,14,15,16=3.3", "34,35=1.35"], ["0,13,14,15,16,34,35=3.3"], ["0,14=3.3", "13,15,16=1.8", "34,35=1.5"]],
        "vccint_net": [None, "+1V0_FPGA_CORE"], "vccbram_net": [None, "+1V0_BRAM"], "vccaux_net": [None, "+1V8_FPGA_AUX"],
        "vccbatt_net": [None, "+1V8_BATT"], "mgtavcc_net": [None, "+1V0_MGT"], "mgtavtt_net": [None, "+1V2_MGT"],
        "extra": [0.0, 0.5, 1.0], "io_units": [False, True], "ref_u": REF, "ref_c": REF},
    Pins: {
        "label": KINDS, "clock_bus": ["CLK", "", "REFERENCE_CLOCKS"], "long_labels": [False, True],
        "no_netclasses": [False, True], "banks": [[], ["14"], ["34", "35"]], "open_unused": [False, True],
        "vref_net": [None, "VREF_CH0"], "internal_vref": [[], ["35=0.675"]], "ref_u": REF, "ref_c": REF},
    Crystal: {
        "mpn": ["ABM8-272-T3", "ABM8-12.000MHZ-B2-T"], "rs": ["0R", "330R", "none"], "rf": ["1M", "none"],
        "rc_case": CASES, "xin_net": [None, "XI", "FPGA_REFERENCE_XIN"], "xout_net": [None, "XO", "FPGA_REFERENCE_XOUT"],
        "net_type": KINDS, "ref_y": REF, "ref_r": REF, "ref_c": REF},
    Clock: {
        **OSCILLATORS, "rs": ["33R", "none"], "r_case": CASES,
        "mpn": ["ASE-1.8432MHZ-L-C-T", "ASDMB-1.544MHZ-LC", "ASEMB-1.8432MHZ-LC-T", "ASFLMB-1.8432MHZ-LR-T"]},
    DiffClock: {
        **OSCILLATORS, "r_case": CASES, "net_class": CLASS,
        "mpn": ["AX3DAF1-156.2500T", "AX3PAF1-156.2500T", "AX3HAF1-100.0000T", "AX5DCF1-156.2500", "AX7DAF2-322.265625T"],
        "coupling": [None, "dc", "ac", "open"], "receiver": ["bare", "complete"], "r_top": OHMS, "r_bot": OHMS,
        "r_emitter": OHMS, "r_series": OHMS, "r_shunt": ["49R9", "150R"], "r_diff": ["100R", "49R9"],
        "r_bias": ["49R9", "10k"], "bias_net": [None, "+1V3", "+1V3_CLOCK_BIAS"], "bias_volts": [None, 1.3]},
    DiffConverter: {
        **CONVERSIONS, "source": ["lvds", "lvpecl", "hcsl", "lphcsl", "cml"], "sink": ["lvds", "lvpecl", "hcsl", "cml"],
        "receiver": ["bare", "biased", "complete"], "vcc": [2.5, 3.3], "vcc_source": [None, 2.5, 3.3],
        "vcc_source_net": [None, "+2V5", "+2V5_SERDES_DRIVER"], "r_series": OHMS, "r_load": OHMS,
        "r_pullup": ["none", "49R9"], "r_atten": OHMS, "r_diff": ["100R", "49R9"], "r_top": [None, "82R5"],
        "r_bot": [None, "127R"], "net_class": CLASS},
    FromLvcmos: {
        **CONVERSIONS, "sink": ["differential", "crystal", "lvcmos"], "vcc_source": [2.5, 3.3], "vcc": [1.8, 2.5, 3.3],
        "r_series": OHMS, "r_top": [None, "100R"], "r_bot": [None, "100R"], "r_ref_top": ["1k", "4k99"]},
    RailFilter: {
        "preset": ["lc-1a-z0.7", "lc-3a-z1.0", "lc2-1a", "esr-3a", "rc2-20ma", "lcrs-100ma", "lcrl-1a", "notch-1a", "lcfb-100ma", "cm-12v-2a", "fbd-100ma"],
        "stages": [[], [f"L=IHLP2020BZEK1R0M01 C=3x{U22},{N1},{C47P} RD=0R22 CD=4x{U22}", f"FB=BLM21SP601SN1D C={U22} RP=1R"],
                   [f"R=0R1 L=IHLP2020BZEK1R0M01 RP=0R47 C={U22} RD=0R22 CD={C47P}", f"R=0R1 C={C47P}"],
                   [f"L=IHLP2020BZEK1R0M01 RP=0R33 LP=IHLP0806ABEZR47M5A C={U22}", f"L=IHLP2020BZEK1R0M01 RP=1R RN=1R CN=GRM2165C1H333GA01D C={U22}"],
                   [f"R=0R1 L=IHLP2020BZEK1R0M01 RP=0R33 LP=IHLP0806ABEZR47M5A RN=1R CN=GRM2165C1H333GA01D C={C47P}"]],
        "vin": [3.3, 5.0], "iout": [0.02, 0.1], "min_damping": [0.0], "cm_choke": [None, None, "744273501", "744206", "ACM7060-701-2PL-TL01"], "gnd_in_net": ["GND_IN", "GND_CHASSIS"], "ref_fl": REF,
        "input_caps": [[], ["none"], [U22], [N1, U22, C47P]],
        "vin_net": RAILS, "vout_net": [None, "+3V3A", "+3V3_CLOCKS_ANALOG_FILTERED"],
        "ref_l": REF, "ref_fb": REF, "ref_r": REF, "ref_c": REF},
    Tps7a30: CERAMIC,
    Tps7a33: CERAMIC,
    Tps723: CERAMIC,
    Lm2991: {**NEGATIVE, "input_caps": [[C47P], [C47P] * 2], "output_caps": [[C47P], [C47P] * 3],
             "nr_cap": ["none", C10N], "ff_cap": ["none", C10N]},
    Rp2040: {**RASPBERRY_PI, "clock": ["ABM8-272-T3", "ASE-12.000MHZ-L-C-T"]},
    Rp2350: {**RASPBERRY_PI, "clock": ["ABM8-272-T3", "ASE-25.000MHZ-L-C-T"], "part": ["RP2350A", "RP2350B"], "ref_l": REF},
    SfpPorts: {
        "ports": [1, 2, 4], "kind": ["sfp", "sfp+"], "bus": ["SFP{n}", "FRONT_PANEL_SFP{n}"], "first_port": [0, 1, 10],
        "control": [["FAULT", "-", "ABS", "SCL", "SDA", "GND", "GND", "RS1"], ["-"] * 5 + ["GND"] * 3],
        "data_alias": ["SFP_DATA", ""], "control_alias": ["SFP_CTL", ""], "data_label": KINDS, "control_label": KINDS,
        "vcc_net": ["+3V3", "+3V3_CLOCKS_ANALOG"], "pull_net": [None, "+3V3_AUX"], "host_caps": [[U22, N1], [U22, U22, N1]],
        "tx_caps": [[U22, N1], [U22, U22, N1]], "rx_caps": [[U22, N1], [U22, U22, N1]], "chassis_net": ["GND", "CHASSIS"],
        "no_netclasses": [False, True], "ref_j": REF, "ref_l": REF, "ref_r": REF, "ref_c": REF,
        **{f"r_{pin}": ["none", "4.7k"] for pin in ("tx_fault", "rx_los", "mod_abs", "scl", "sda", "tx_disable", "rs0", "rs1")}},
    ads1299_gen.Ads1299: {
        "channels": [None, 1, 3], "n_pins": ["bus", "ref", "avdd"], "clock": ["internal", "external", "output"],
        "reference": ["internal", "external"], "avdd": [5.0, 2.5], "avdd_net": ["+5VA", "+2V5_ANALOG_EEG"],
        "avss": [0.0, -2.5], "avss_net": ["GND", "-2V5", "-2V5_ANALOG_EEG"], "dvdd": [3.3, 1.8], "dvdd_net": RAILS[1:],
        "vref_net": ["VREF4V5", "VREF4V5_EEG_LOW_NOISE"], "electrodes": ["EEG", "ELECTRODE_HEADSET_A"],
        "electrode_type": KINDS, "bus": ["ADS", "ADS_LEFT_HEMISPHERE"], "bus_type": KINDS,
        "control_bus": ["ADS_CTL", "ADS_LEFT_HEMISPHERE_CTL"], "clk_net": ["ADS_CLK", "ADS_CLK_2M048_SHARED"],
        "control_type": KINDS, "gpio_bus": ["", "ADS_GPIO", "LEFT_HEMISPHERE_TRIGGER"], "no_bias": [False, True],
        "avdd_caps": [["GRM188R61E106KA73D", N1], ["GRM188R61E106KA73D"] + [N1] * 7], "avss_caps": [["GRM188R61E106KA73D", N1]], "vref_caps": [["GRM188R61E106KA73D"], ["GRM188R61E106KA73D", N1, U1]],
        "vcap3": [[U1, N1], [U1, N1, N1]], "ref_u": REF, "ref_r": REF, "ref_c": REF},
    InputMux: {
        "channels": [2, 4, 8], "first_channel": [1, 7], "vdd": [5.0, 2.5], "vdd_net": ["+5VA", "+2V5_ANALOG_EEG"],
        "vss": [0.0, -2.5], "vss_net": ["GND", "-2V5", "-2V5_ANALOG_EEG"], "logic": [3.3, 1.8], "data_rate": [250, 16000],
        "tvs": ["PESD5V0V1BL", "none"], "r": ["1k", "4.99k"], "c": ["GRM1555C1H472JE01D", "GRM1885C1H472JA01D"], "r_case": CASES,
        "inputs": ["EEG_IN", "ELECTRODE_HEADSET_A_IN"],
        "input_type": KINDS, "electrodes": ["EEG", "ELECTRODE_HEADSET_A"], "electrode_type": KINDS,
        "control_bus": ["MUX", "LEFT_HEMISPHERE_MUX"], "control_type": KINDS, "en": ["supply", "bus"], "shared_address": [False, True],
        "vdd_caps": [[N1], [U1, N1], [U1, N1, N1]], "vss_caps": [[N1], [U1, N1]], "ref_u": REF, "ref_d": REF, "ref_r": REF, "ref_c": REF},
    lmk1c_gen.Buffer: {
        "mpn": ["LMK1C1106PWR", "LMK1C1108PWR"], "vdd": [3.3, 1.8], "vdd_net": RAILS[1:], "in_net": ["CLK_2M048", "OSC_REFERENCE_CLOCK_2M048"],
        "in_type": KINDS, "out": [["ADS_CLK1", "FPGA_CLK"], ["-", "-", "A", "-", "-", "B"], ["CLK_LEFT_HEMISPHERE_ADC", "-", "B", "C", "D", "E"]],
        "caps": [["GRM155R61C105KA12D"] + ["GRM155R71C104KA88D"] * 3, ["GRM155R71C104KA88D"] * 6],
        "out_type": KINDS, "rs": ["none", "33R"], "en_signal": [None, "CLK_BUFFER_ENABLE"], "en_signal_type": KINDS,
        "ref_u": REF, "ref_r": REF, "ref_c": REF},
    QspiFlash: {
        "part": ["W25Q16JVSNIQ", "W25Q128JVPIQ"], "bus": ["RP_QSPI", "MCU_MAIN_QSPI"], "label": KINDS,
        "vdd_net": ["+3V3", "+3V3_CLOCKS_ANALOG"], "vdd_caps": [[N1], [N1, U1, U1]], "r_cs": [None, "10k"],
        "no_netclasses": [False, True], "ref_u": REF, "ref_r": REF, "ref_c": REF},
    UsbC: {
        "vbus_net": ["VBUS", "VBUS_FRONT_PANEL"], "cc": [["USB_CC1", "USB_CC2"], ["USB_FRONT_PANEL_CC1", "USB_FRONT_PANEL_CC2"]],
        "cc_type": KINDS, "usb_nets": [["USB_DP", "USB_DN"], ["USB_FRONT_PANEL_DP", "USB_FRONT_PANEL_DN"]], "usb_type": KINDS,
        "shield_net": ["GND", "CHASSIS", "CHASSIS_FRONT_PANEL", "GND_CHASSIS"], "tvs": ["SMBJ22A", "PTVS22VP1UP", "none"],
        "cc_esd": ["PESD24VS2UT", "none"], "usb_esd": ["PESD5V0X2UT", "none"], "rd": ["none", "5k1"], "no_netclasses": [False, True],
        "ref_j": REF, "ref_d": REF, "ref_r": REF},
    PdSink: {
        "vmax": [9, 15, 20], "vmin": [5, 9, 20], "i_op": [0.0, 1.5, 3.0], "i_max": [1.5, 3.0, 5.0],
        "vbus_net": ["VBUS", "VBUS_FRONT_PANEL"], "vout_net": [None, "+20V_USB_SUPPLY"], "vin_3v3_net": [*RAILS, "none"],
        "cc": [["USB_CC1", "USB_CC2"], ["USB_FRONT_PANEL_CC1", "USB_FRONT_PANEL_CC2"]], "cc_type": KINDS,
        "signals": [["VBUS_GOOD"], ["SINK_EN_N", "CAP_MIS"], ["VBUS_GOOD", "FAULT_IN_N"], ["PLUG_FLIP", "SCL", "SDA"], [*SIGNALS]],
        "bus": ["PD", "USB_FRONT_PANEL"], "bus_alias": ["USB_PD", ""], "label": KINDS,
        "vbus_caps": [["GRM31CR71H475KA12L"], ["GRM31CR71H475KA12L", "GRM155R71H103KA88D"]],
        "vout_caps": [["EEHZA1V470P"], ["EEHZA1V470P", "GRM31CD71H106KE11L", "GRM31CD71H106KE11L"]],
        "ref_u": REF, "ref_q": REF, "ref_r": REF, "ref_c": REF},
    Ft232h: {
        "part": ["FT232HL-REEL", "FT232HQ-REEL"], "mode": ["fifo", "async-fifo", "uart", "mpsse"], "bus": ["FT", "USB_BRIDGE_FIFO"],
        "signals": [[], [*(f"S{i}" for i in range(15)), "-", "GPIO_8", "GPIO_9"]], "bus_alias": [None, ""],
        "label": KINDS, "power": ["3v3", "5v", "bus"], "supply_net": [None, "+3V3_CLOCKS_ANALOG"], "vcc_net": [None, "+3V3_USB_BRIDGE_ONLY"],
        "vbus_max": [5.5], "sense_net": [None, "USB_FRONT_PANEL_VBUS_GOOD"], "sense_type": KINDS,
        "usb_nets": [["USB_DP", "USB_DN"], ["USB_FRONT_PANEL_DP", "USB_FRONT_PANEL_DN"]], "usb_type": KINDS,
        "reset_net": [None, "FT_RESET_N", "USB_BRIDGE_FIFO_RESET_N"], "eeprom": ["93LC56BT-I/OT", "93LC56B-I/SN", "none"],
        "supply_caps": [["GRM155R61C475ME01D"], ["GRM155R61C475ME01D", N1, N1]], "vcc_caps": [["GRM155R61A475ME01D"] + [N1] * n for n in (4, 6)],
        "no_netclasses": [False, True], "ref_u": REF, "ref_y": REF, "ref_fb": REF, "ref_r": REF, "ref_c": REF},
}

# Not in the drawing, or just another value in the same place
FIXED = {
    "strict", "rth_ja", "ref_pwr", "ambient", "footprint", "symbol_lib", "part", "pinout", "names", "labels", "zq", "load_step",
    "vin_tol", "vout_tol", "vdd_tol", "vldoin_tol", "en_rail", "en_rail_tol", "en_on", "en_on_tol", "cl_tol", "c_stray",
    "inductor", "r_case", "boot_cap", "bias_cap", "vin_cap", "refin_cap", "refout_cap", "vref_cap", "cap",
    "coupling_cap", "en_r", "pg_r", "en_cap", "c1", "c2", "gm", "r_out", "r_ref_bot", "vccint", "vccbram", "vccaux", "vdd",
    "vout", "iout", "vin", "cap_680u", "cap_330u", "cap_100u", "cap_47u", "cap_4u7", "cap_0u47", "cap_0u1",
    "dvdd_caps", "osc_cap", "r_run", "r_usb", "r_xtal", "swd_footprint", "usb_nets", "vreg_in_cap", "vreg_out_cap",
    "xtal_caps", "avdd_cap", "r_avdd", "signals", "connector",
    "vref", "r_bias", "r_fb", "c_fb", "vcap1", "vcap2", "vcap4",
    "freq", "atten", "freq2", "atten2", "max_drop", "load", "source_r", "source_l", "no_plot", "vbus_max", "fet", "c_downstream", "cc_cap", "ldo_3v3_cap", "ldo_1v5_cap", "vin_3v3_cap", "protected", "sense_min", "sense_max", "r_sense",
    "usb_class", "crystal", "bead", "cap_100n", "r_clk", "cage", "data", "vcc", "vcc_tol", "l_tx", "l_rx", "netclass", "ref_cage"}


def variants(template: type[Block], count: int, seed: int) -> Iterator[tuple[dict[str, Any], Block]]:
    """`count` valid designs and the options that make them: some with a few options changed, some with
    most. Combinations that the template refuses are skipped."""
    rng = random.Random(f"{template.__module__} {seed}")
    choices, found = CHOICES[template], 0
    for _ in range(50 * count):
        share = rng.choice((0.15, 0.4, 0.8))
        options = {name: rng.choice(values) for name, values in choices.items() if rng.random() < share}
        try:
            block = template(**options)
        except ValueError:                      # DesignError is one
            continue
        yield options, block
        found += 1
        if found == count:
            return


def missing() -> list[str]:
    """Options that are neither tried nor fixed, and entries of CHOICES that a template doesn't have."""
    wrong = []
    template: Any                               # Block is not a dataclass, the templates are
    for template, choices in CHOICES.items():
        names = {f.name for f in dataclasses.fields(template) if f.init}
        wrong += [f"{template.__module__}: {name}" for name in sorted((names - set(choices) - FIXED) | (set(choices) - names))]
    return wrong
