"""Drawing rules from CONTRIBUTING.md, checked on every template with its options in use."""
import math
from typing import Any

import pytest
from helpers import placed

import ads1299_gen
import lmk1c_gen
import ap61300_gen
import ap63356_gen
import ap63356_inv_gen
import lm1117_gen
import lm3480_gen
import tlv767_gen
import tlv1117_gen
import tps7a20_gen
import max20408_gen
from abm_gen import Crystal
from artix7_gen import Supplies
from artix7_io_gen import Pins
from clearclock_gen import DiffClock
from cmos_gen import Clock
from conn_gen import Conn
from ddr3_gen import Ddr3
from diffconv_gen import DiffConverter
from filter_gen import RailFilter
from ft232h_gen import Ft232h
from kicad_blocks import Block
from kicad_blocks.sexpr import parse
from kicad_blocks.symbols import library_pins
from led_gen import Leds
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

DESIGNS: dict[str, Block] = {
    "lm1117": lm1117_gen.Ldo(), "lm3480": lm3480_gen.Ldo(iout=0.03), "tlv1117": tlv1117_gen.Ldo(vout=2.0),
    "tlv767": tlv767_gen.Ldo(package="DGN", iout=0.4, vin=6), "tlv767 net": tlv767_gen.Ldo(vout=2.0, en_signal="EN"),
    "tps7a20": tps7a20_gen.Ldo(package="DQN"),
    "ap61300": ap61300_gen.Buck(), "ap61300 net": ap61300_gen.Buck(en_signal="PG_1V0"),
    "max20408": max20408_gen.Buck(), "max20408 pull-up": max20408_gen.Buck(pg_net="+3V3", pg_rail=3.3),
    "ap63356": ap63356_gen.Buck(), "ap63356 net": ap63356_gen.Buck(en_signal="PG_1V0", pg_type="hierarchical"),
    "ap63356 all": ap63356_gen.Buck(vin=24, vin_on=10, vin_off=8.8, r_comp="42.2k", c_comp="GRM155R71H152KA01D",
                                    c_comp_hf="GRM1555C1H150JA01D", pg_net="+3V3", pg_rail=3.3, pg_type="global"),
    "ap63356 inv": ap63356_inv_gen.Inverter(),
    "ap63356 inv uvlo": ap63356_inv_gen.Inverter(vin_on=10, vin_off=4, clamp="none", ff_cap="none"),
    "tps51200": Ldo(), "tps51200 pgood": Ldo(pg=True),
    "tps51200 rails": Ldo(vldoin=1.5, pg=True, pg_net="+1V8", pg_rail=1.8, en_signal="S3_N"),
    "ddr3": Ddr3(), "ddr3 x32": Ddr3(dq=["0-7", "8-15", "16-23", "24-31"], bus_type="hierarchical"),
    "ddr3 small": Ddr3(dq=["8-15"], vdd_caps=["GRM155R61C105KA12D"], vref_caps=["GRM155R71C104KA88D"]),
    "artix7": Supplies(), "artix7 gtp": Supplies(mgtavcc_net="+1V0_MGT", mgtavtt_net="+1V2_MGT", extra=1.0),
    "artix7 io": Pins(), "artix7 io local": Pins(label="local"), "artix7 io sheet": Pins(label="hierarchical", banks=["14", "35"]),
    "crystal": Crystal(), "crystal bare": Crystal(rs="none", rf="none", net_type="global"), "cmos": Clock(rs="none", out_type="global"),
    "cmos enable": Clock(en_signal="EN", en_signal_type="hierarchical", input_caps=["GRM155R71C104KA88D"] * 3),
    "lvds": DiffClock(), "lvds bias": DiffClock(mpn="AX5DCF1-156.2500", bias_net="+1V3_VOCM", bias_volts=1.3),
    "lvpecl": DiffClock(mpn="AX3PAF1-156.2500T"), "lvpecl ac": DiffClock(mpn="AX3PAF1-156.2500T", coupling="ac"),
    "hcsl ac": DiffClock(mpn="AX3HAF1-100.0000T", coupling="ac", out_type="hierarchical", en_signal="EN"),
    "hcsl to lvds": DiffConverter(), "lvpecl to cml": DiffConverter(source="lvpecl", sink="cml", in_type="global", out_type="global"),
    "cml to hcsl": DiffConverter(source="cml", sink="hcsl", r_pullup="49R9", vcc_source=2.5, vcc_net="+3V3_CLOCKS"),
    "lvds to lvds": DiffConverter(source="lvds", net_class="none"),
    "lvcmos to diff": FromLvcmos(), "lvcmos to xtal": FromLvcmos(sink="crystal", in_type="hierarchical", out_type="global"),
    "lvcmos down": FromLvcmos(sink="lvcmos", vcc=1.8), "active low": DiffClock(mpn="AX7DAF2-322.265625T"),
    "rp2040": Rp2040(), "rp2040 bare": Rp2040(run_tied=True, no_usb=True, no_swd_header=True, label="hierarchical"),
    "rp2040 gpio": Rp2040(gpio=["0-3=A", "4-7=SPI:RX,CS,SCK,TX", "9=LED"], qspi_type="global", usb_type="local"),
    "rp2350": Rp2350(), "rp2350 b": Rp2350(part="RP2350B", gpio=["0-7=A", "8-15=B", "40-47=ADC"], label="local", run_tied=True),
    "rp2040 external": Rp2040(core_net="+1V1", clock="ASE-12.000MHZ-L-C-T", vdd_caps=["GRM155R71C104KA88D"] * 14),
    "rp2350 external": Rp2350(core_net="+1V1", clock="ASE-25.000MHZ-L-C-T", name="MCU_MAIN"), "rp2350 b regulator": Rp2350(part="RP2350B"),
    "qspi flash": QspiFlash(), "qspi flash pull-up": QspiFlash(part="W25Q128JVPIQ", r_cs="10k", label="global"),
    "artix7 battery": Supplies(vccbatt_net="+1V8_BATT"),
    "sfp": SfpPorts(), "sfp 2": SfpPorts(ports=2, chassis_net="CHASSIS", data_label="local", control_label="hierarchical", r_rs1="10k",
                                         control=["FAULT", "-", "ABS", "SCL", "SDA", "GND", "GND", "RS1"]),
    "sfp 4": SfpPorts(ports=4, control=["-"] * 5 + ["GND"] * 3, r_sda="none"),
    "tps7a30": Tps7a30(), "tps7a30 bare": Tps7a30(nr_cap="none", ff_cap="none", en_signal="EN_NEG_RAIL"),
    "tps7a33": Tps7a33(), "tps723": Tps723(), "tps723 net": Tps723(en_signal="NEG_EN", en_signal_type="global"),
    "filter": RailFilter(), "filter rc": RailFilter(preset="rc2-20ma"), "filter bead": RailFilter(preset="fbd-100ma"),
    "filter 2": RailFilter(preset="lc2-3a", min_damping=0, source_l=1e-6, input_caps=["GRM21BR61E226ME44L"] * 2), "filter esr": RailFilter(preset="esr-3a"),
    "filter choke": RailFilter(preset="cm-12v-2a"), "filter choke rc": RailFilter(preset="rc-20ma", cm_choke="744206"),
    "filter rl": RailFilter(preset="lcrl-1a"), "filter notch": RailFilter(preset="notch-1a"),
    "filter all": RailFilter(vin=3.3, iout=0.5, min_damping=0, stages=[
        "R=0R1 L=IHLP2020BZEK1R0M01 RP=1R C=4xGRM21BR61A226ME44L RD=0R47 CD=2xGRM21BR61A226ME44L", "FB=BLM21SP601SN1D C=GRM21BR61A226ME44L"]),
    "usb_c": UsbC(), "usb_c 5v": UsbC(vbus_max=5.5, tvs="PTVS6V0P1UP", rd="5k1", shield_net="CHASSIS", cc_type="local", usb_type="local"),
    "usb_c bare": UsbC(tvs="none", cc_esd="none", usb_esd="none", no_netclasses=True),
    "tps25730": PdSink(), "tps25730 all": PdSink(vmin=9, vmax=15, i_op=3.0, i_max=3.0, signals=[*SIGNALS], label="hierarchical", protected=True),
    "tps25730 local": PdSink(vin_3v3_net="+3V3", cc_type="local", label="local", signals=["DBG_ACC", "SCL", "SDA"]),
    "ft232h": Ft232h(), "ft232h bus": Ft232h(power="bus", vbus_max=5.5, mode="mpsse", eeprom="none", reset_net="FT_RST_N", label="hierarchical"),
    "ft232h 5v": Ft232h(power="5v", mode="uart", sense_net="PLUGGED", sense_type="local", usb_type="local", part="FT232HQ-REEL"),
    "buffer": lmk1c_gen.Buffer(),
    "buffer rs": lmk1c_gen.Buffer(mpn="LMK1C1108PWR", rs="22R", en_signal="CLK_EN", out=["A", "B", "-", "C", "-", "-", "-", "D"]),
    "ads1299": ads1299_gen.Ads1299(),
    "ads1299 bipolar": ads1299_gen.Ads1299(n_pins="ref", avdd=2.5, avdd_net="+2V5", avss=-2.5, avss_net="-2V5",
                                           clock="external", reference="external", channels=6, gpio_bus="ADS_GPIO"),
    "tmux1109": InputMux(), "tmux1109 bipolar": InputMux(channels=2, vdd=2.5, vdd_net="+2V5", vss=-2.5, vss_net="-2V5", logic=1.8,
                                                         en="bus", tvs="none", input_type="local"),
    "ads1299 srb1": ads1299_gen.Ads1299(n_pins="avdd"),
    "ads1299 small": ads1299_gen.Ads1299(part="ADS1299-4PAG", clock="output", no_bias=True),
    "lm2991": Lm2991(), "lm2991 net": Lm2991(en_signal="NEG_OFF", en_signal_type="hierarchical"),
    "led": Leds(), "led odd": Leds(leds=7, bus_kind="local", pulldown="none"),
    "led long": Leds(leds=8, grid="2x2", bus="FPGA_STATUS_LED_N", bus_kind="global"),
    "conn": Conn(), "conn shield": Conn(size="2x04", shell="shield", shell_rc=True, pins=["1-4=D[0..3]:esd", "5-8=GND"]),
    "conn mp": Conn(size="1x06", shell="mp", shell_net="CHASSIS", label="hierarchical",
                    pins=["1-2=+12V:tvs,fb,cap", "3=CAN.H:esd,r=10R", "4=CAN.L:esd,r=10R", "5=FAULT_N:pu=10k,pd=100k", "6=GND"]),
    "conn array": Conn(pins=["1=+3V3:tvs", "2=GND", "3=A:esd=PESD5V0L4UF,r=33R", "4=B:esd=PESD5V0L4UF",
                             "5=C:esd=PUSB3AB4", "6=D:esd=PUSB3AB4", "7=E:esd=PRTR5V0U4D", "8=F:esd=NUP1301", "10=GND"]),
    "conn plain": Conn(size="2x03", numbering="counter_clockwise", label="local", pins=["1=+5V", "2=A", "3=B:esd", "4=nc", "6=GND"])}


def point(at: Any) -> tuple[float, float]:
    return round(float(at[1]), 3), round(float(at[2]), 3)


@pytest.mark.parametrize("name", DESIGNS)
def test_power_symbols_keep_their_distance(name: str) -> None:
    """Each hangs on the end of one wire, with no junction or part there."""
    items: Any = parse(DESIGNS[name].schematic())
    ends: list[tuple[float, float]] = []
    junctions, power = set(), []
    for item in items:
        if item[0] == "wire":
            ends += [point(p) for p in item[1][1:]]
        elif item[0] == "junction":
            junctions.add(point(item[1]))
        elif item[0] == "symbol" and str(item[1][1]).startswith("a7_board:") and "#PWR" in str(item):
            power.append((str(item[1][1]), point(item[2])))
    assert power
    assert [(net, at) for net, at in power if ends.count(at) != 1 or at in junctions] == []


@pytest.mark.parametrize("name", DESIGNS)
def test_wires_leave_pins_straight(name: str) -> None:
    """A wire on a pin goes on in the pin's direction before it turns."""
    items: Any = parse(DESIGNS[name].schematic())
    library = {str(s[1]): library_pins(s) for s in next(i for i in items if i[0] == "lib_symbols")[1:]}
    wires = [[point(p) for p in item[1][1:]] for item in items if item[0] == "wire"]
    bent = []
    for item in (i for i in items if i[0] == "symbol"):
        turn = math.radians(float(item[2][3]))
        unit = next(int(c[1]) for c in item if c[0] == "unit")
        ref = next(str(c[2]) for c in item if c[0] == "property" and str(c[1]) == "Reference")
        for pin in library[str(item[1][1])]:
            if pin.unit not in (0, unit) or ref.startswith("#"):
                continue
            end = placed(item, pin.x, pin.y)
            out = math.radians(pin.angle) + turn + math.pi
            if any(c[0] == "mirror" for c in item):
                out = math.pi - out
            others = [b if a == end else a for a, b in wires if end in (a, b)]
            ahead = [o for o in others if (o[0] - end[0]) * math.cos(out) - (o[1] - end[1]) * math.sin(out) > 1.2]
            if others and not ahead:
                bent.append(f"{ref} pin {pin.number}")
    assert bent == []


@pytest.mark.parametrize("name", DESIGNS)
def test_no_pin_touches_a_passing_wire(name: str) -> None:
    """KiCad connects a pin whose end lies on a wire. Ends meet at ends here, so that is a mistake."""
    items: Any = parse(DESIGNS[name].schematic())
    library = {str(s[1]): library_pins(s) for s in next(i for i in items if i[0] == "lib_symbols")[1:]}
    wires = [sorted(point(p) for p in item[1][1:]) for item in items if item[0] == "wire"]
    touching = []
    for item in (i for i in items if i[0] == "symbol"):
        unit = next(int(c[1]) for c in item if c[0] == "unit")
        for pin in library[str(item[1][1])]:
            if pin.unit in (0, unit):
                end = placed(item, pin.x, pin.y)
                if any(a < end < b and (a[0] == end[0] == b[0] or a[1] == end[1] == b[1]) for a, b in wires):
                    touching.append(f"{item[1][1]} pin {pin.number}")
    assert touching == []


@pytest.mark.parametrize("name", DESIGNS)
def test_labels_have_a_straight_bit_of_wire(name: str) -> None:
    """A global or hierarchical label is at the end of one horizontal wire or bus, not on a corner."""
    items: Any = parse(DESIGNS[name].schematic())
    wires = [[point(p) for p in item[1][1:]] for item in items if item[0] in ("wire", "bus")]
    for item in (i for i in items if i[0] in ("global_label", "hierarchical_label")):
        at = point(next(c for c in item if c[0] == "at"))
        ends = [b if a == at else a for a, b in wires if at in (a, b)]
        assert len(ends) == 1 and ends[0][1] == at[1], f"{item[1]}: {ends}"


@pytest.mark.parametrize("name", DESIGNS)
def test_parts_on_the_board_have_a_footprint(name: str) -> None:
    """The generic connector is the one exception: it has no part, and --footprint is empty unless given."""
    design = DESIGNS[name]
    items: Any = parse(design.schematic())
    missing = []
    for item in (i for i in items if i[0] == "symbol"):
        fields = {str(c[1]): str(c[2]) for c in item if c[0] == "property"}
        connector = isinstance(design, Conn) and fields["Reference"] == f"J{design.ref_j}" and not design.footprint
        if str(next(c[1] for c in item if c[0] == "on_board")) == "yes" and not fields.get("Footprint") and not connector:
            missing.append(fields["Reference"])
    assert missing == []
