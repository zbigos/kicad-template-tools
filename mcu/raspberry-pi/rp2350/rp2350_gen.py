#!/usr/bin/env python3
"""Generate an RP2350 with its supplies, core regulator, crystal, USB and debug port as a KiCad 10 schematic.

    python3 rp2350_gen.py                                   # RP2350A, nothing on the GPIOs
    python3 rp2350_gen.py --part RP2354B --gpio 0=UART_TX 1=UART_RX 32-47=DATA -o rp2354b.kicad_sch

or, as a library:

    from rp2350_gen import Rp2350
    Rp2350(part="RP2350B", gpio=["0=UART_TX", "32-47=DATA"], ref_u=6).write("rp2350.kicad_sch")

The flash is not included: its signals leave on a bus. R and C are gigalib part numbers.
Invalid designs raise DesignError listing every problem found.
"""
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[3] / "common")]
from kicad_blocks import Cap, DesignError, Sheet, Text, cap, inductor, main, resistor  # noqa: E402
from kicad_blocks.sheet import value_only  # noqa: E402
from kicad_blocks.banks import CAP_PITCH  # noqa: E402
from kicad_rp import Chip, Microcontroller  # noqa: E402
from kicad_rp.layout import draw_external_core  # noqa: E402
from rp2350_pins import CHIPS  # noqa: E402

# RP2350 datasheet, Release 9; Hardware design with RP2350, Release 3
C_IN = 4.7e-6                       # F, at least: datasheet 6.3.8.2
C_OUT, C_OUT_TOL = 4.7e-6, 0.2      # F: datasheet 6.3.8.2
C_DVDD_FAR = 4.7e-6                 # F, at the DVDD pin furthest from the regulator: datasheet 6.1.3
L_CORE, ISAT_MIN, DCR_MAX = 3.3e-6, 1.5, 0.25     # H, A, ohm: datasheet 6.3.8.2
C100N = "GRM155R71C104KA88D"
R_AVDD, C_AVDD = 33.0, 4.7e-6       # ohm, F, filter of VREG_AVDD: guide 2.1


@dataclass
class Rp2350(Microcontroller):
    PART, KEY, WHAT = "RP2350", "rp2350", "microcontroller"

    part: str = "RP2350A"           # RP2350A, RP2350B, or with 2 MB of flash inside RP2354A, RP2354B
    inductor: str = "AOTA-B201610S3R3-101-T"    # its dot has to be pin 1
    vreg_in_cap: str = "GRM155R61A475MEAAD"
    vreg_out_cap: str = "GRM155R61A475MEAAD"
    dvdd_caps: list[str] = field(default_factory=list)      # default: 2x 100 nF and 4.7 uF, or 3x 100 nF with core_net
    avdd_cap: str = "GRM155R61A475MEAAD"
    r_avdd: str = "ERJ2RKF33R0X"
    ref_l: int = 1

    def find_chip(self) -> Chip:
        if self.part not in CHIPS:
            raise DesignError([f"part={self.part!r}: use {', '.join(sorted(CHIPS))}."])
        return CHIPS[self.part]

    def read_core(self) -> tuple[Cap, list[Cap]]:
        """With the regulator, the last one belongs to VREG_AVDD. Without it, that pin shares the supply."""
        if self.core_net:
            return cap(self.vreg_in_cap), [cap(c) for c in self.dvdd_caps or [C100N] * 3]
        self.c_avdd = cap(self.avdd_cap)
        dvdd = self.dvdd_caps or [C100N, C100N, "GRM155R61A475MEAAD"]
        return cap(self.vreg_in_cap), [*(cap(c) for c in (self.vreg_out_cap, *dvdd)), self.c_avdd]

    @property
    def supplied(self) -> tuple[str, ...]:
        return (*self.chip.supplies, "VREG_AVDD") if self.core_net else self.chip.supplies

    def check_core(self) -> None:
        if self.c_vreg_in.farads < 0.99 * C_IN:
            self.errors.append(f"VREG_VIN cap {self.c_vreg_in}: the datasheet asks for 4.7 uF or more.")
        if self.core_net:
            self.check_count("DVDD", self.c_core, len(self.chip.numbers["DVDD"]))
            return
        self.coil, self.r_avdd_part = inductor(self.inductor), resistor(self.r_avdd, "0402")
        self.check_inductor()
        out, dvdd = self.c_core[0], self.c_core[1:-1]
        if abs(out.farads / C_OUT - 1) > C_OUT_TOL:
            self.errors.append(f"Core regulator output cap {out}: it has to be 4.7 uF +/-20 %, no more either. "
                               f"Capacitors for the DVDD pins go into dvdd_caps.")
        if self.c_avdd.farads < 0.99 * C_AVDD:
            self.errors.append(f"VREG_AVDD cap {self.c_avdd}: the filter needs 4.7 uF.")
        self.check_ohms("VREG_AVDD", self.r_avdd_part, R_AVDD, "Raspberry Pi's guide specifies 33 Ohm.")
        self.check_rating("VREG_AVDD", [self.c_avdd], 3.3)
        self.check_count("DVDD", dvdd, len(self.chip.numbers["DVDD"]))
        if not any(c.farads >= 0.99 * C_DVDD_FAR for c in dvdd):
            self.warnings.append("dvdd_caps has no 4.7 uF. The datasheet asks for one at the DVDD pin furthest from "
                                 "the regulator.")

    def check_inductor(self) -> None:
        coil = self.coil
        if abs(coil.henries / L_CORE - 1) > 0.01 or coil.tol > 0.2:
            self.errors.append(f"Inductor {coil}: the datasheet asks for 3.3 uH +/-20 %.")
        if coil.isat < ISAT_MIN:
            self.errors.append(f"Inductor {coil}: saturates at {coil.isat:g} A, the datasheet asks for {ISAT_MIN:g} A.")
        if coil.dcr > DCR_MAX:
            self.errors.append(f"Inductor {coil}: {coil.dcr * 1e3:.0f} mOhm, the datasheet allows {DCR_MAX * 1e3:.0f}.")
        if "Polarity" not in coil.fields:
            self.warnings.append(f"Inductor {coil} has no polarity mark. The datasheet asks for one: which way round it "
                                 f"is matters.")

    def notes(self) -> list[str]:
        inside = "for BOOTSEL and a second chip; 2 MB of flash are inside" if self.part[5] == "4" else \
            "the flash itself is not included"
        core = [] if self.core_net else [f"  Core inductor {self.coil}: pin 1, the dot, is on the 1.1 V side"]
        return [*core, f"  Flash bus {self.flash()} ({self.qspi_type}), {inside}"]

    # -- drawing
    def draw_core(self, s: Sheet, lx: float, y: dict[str, float]) -> float:
        if self.core_net:                           # datasheet 6.3.7, Figure 24
            s.no_connect(lx, y["VREG_LX"])
            s.wire((lx, y["VREG_FB"]), (lx - 2.54, y["VREG_FB"]), (lx - 2.54, y["DVDD"] + 8.89))    # crosses DVDD
            s.rail("GND", lx - 2.54, y["DVDD"] + 8.89)
            return draw_external_core(self, s, lx, y["DVDD"])
        self.draw_regulator(s, lx, y)
        return lx

    def draw_regulator(self, s: Sheet, lx: float, y: dict[str, float]) -> None:
        """The inductor next to the chip, then the 1.1 V node that also feeds back to VREG_FB and DVDD, with
        its capacitors further left, and the filter of VREG_AVDD at the end."""
        out, node, coil = y["VREG_LX"], lx - 20.32, lx - 12.7
        s.wire((lx, out), (coil + 2.54, out))
        s.small_net(self.inner("LX"), lx - 7.62, out)
        s.coil(self.coil, self.ref_l, coil, out)
        s.wire((coil - 2.54, out), (node, out))
        s.small_net(self.inner("1V1"), node + 0.635, out)
        s.junction(node, out)
        s.wire((node, out), (node, y["VREG_FB"]))
        s.wire((node, y["VREG_FB"]), (lx, y["VREG_FB"]))
        s.junction(node, y["VREG_FB"])
        s.wire((node, y["VREG_FB"]), (node, y["DVDD"]), (lx, y["DVDD"]))
        left, gnd = node, out + 11.43
        for i, c in enumerate(self.c_core[:-1]):
            x = node - CAP_PITCH * (i + 1)
            s.wire((left, out), (x, out), (x, out + 3.81))
            if i < len(self.c_core) - 2:
                s.junction(x, out)
            self.core_cap(s, c, i, x, out, gnd)
            left = x
        self.draw_filter(s, lx, y["VREG_AVDD"], left - 10.16, out, gnd)

    def draw_filter(self, s: Sheet, lx: float, y: float, x: float, level: float, gnd: float) -> None:
        """VREG_AVDD: a resistor from the supply and a capacitor, level with those of the core supply. The
        supply's symbol keeps clear of the GND symbol of the capacitors above."""
        r, bank = x - 5.08, lx - 2.54 - CAP_PITCH * (len(self.c_vdd) + 1)
        end = r - 5.08 if abs(r - 5.08 - bank) > 6.35 else bank - 7.62
        s.wire((lx, y), (x, y))
        s.small_net(self.inner("AVDD"), lx - 7.62, y)
        s.junction(x, y)
        s.wire((x, y), (r + 2.54, y))
        number = self.first_usb_resistor + (0 if self.no_usb else 2)
        s.part(value_only(self.r_avdd_part), f"R{number}", r, y, 0, {"Reference": Text(r, y + 2.2, 1.27),
                                                                     "Spec": Text(r, y - 1.6)})
        s.wire((r - 2.54, y), (end, y), (end, y - 2.54))
        s.rail(self.vdd_net, end, y - 2.54)
        s.wire((x, y), (x, level + 3.81))
        self.core_cap(s, self.c_avdd, len(self.c_core) - 1, x, level, gnd)

    def core_cap(self, s: Sheet, c: Cap, index: int, x: float, level: float, gnd: float) -> None:
        s.cap(c, self.first_core_cap + index, x, level + 6.35, tight=True)
        s.wire((x, level + 8.89), (x, gnd))
        s.rail("GND", x, gnd)


if __name__ == "__main__":
    main(Rp2350)
