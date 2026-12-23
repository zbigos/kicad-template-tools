"""The clock at XIN: a crystal with its load capacitors, or an oscillator with a CMOS output."""
from itertools import product
from math import floor
from typing import TYPE_CHECKING

from kicad_blocks import Cap, Sheet, Text, cap
from kicad_blocks.parts import Crystal, clock, find_load_cap
from kicad_blocks.sheet import LEFT as START
from kicad_blocks.values import E12, E24, nearest

if TYPE_CHECKING:
    from .base import Microcontroller

STRAY = 3e-12           # F, of the board: Hardware design with RP2040, 2.3.1
LOAD_TOL = 0.1          # ASSUMPTION: the guide accepts 10.5 pF for a 10 pF crystal
RECOMMENDED = "ABM8-272-T3"     # the only crystal in both datasheets and guides
BOOT = 12e6             # Hz, what the USB bootloaders expect
XIN_MAX = 50e6          # Hz, from outside: RP2040 datasheet 2.16, RP2350 datasheet 8.1 and 8.2
# PLL: RP2040 datasheet 2.18.2, RP2350 datasheet 8.6.3
PLL_IN, VCO, FEEDBACK, POST = 5e6, (750e6, 1600e6), range(16, 321), range(1, 8)
USB, USB_TOL = 48e6, 2.5e-3     # Hz; tolerance of a full speed device: USB 2.0, 7.1.11


def load(caps: list[Cap]) -> float:
    a, b = (c.farads for c in caps)
    return a * b / (a + b) + STRAY


def load_caps(xtal: Crystal) -> list[Cap]:
    """Two equal ones. An E12 value if it is as close as the guide's, else E24."""
    ideal = 2 * (xtal.load - STRAY)
    found = None
    for series in (E12, E24):
        found = find_load_cap(nearest(series, ideal)) or found
        if found and abs(load([found, found]) / xtal.load - 1) < 0.051:
            break
    if not found:
        raise ValueError(f"gigalib has no load capacitors for {xtal}. Give two with xtal_caps.")
    return [found, found]


def usb_error(hertz: float) -> float:
    """How far from 48 MHz the PLL's best setting is, as a fraction."""
    outputs = (hertz / ref * feedback / (a * b) for ref in range(1, int(hertz / PLL_IN) + 1) for feedback in FEEDBACK
               if VCO[0] <= hertz / ref * feedback <= VCO[1] for a, b in product(POST, POST) if a >= b)
    return min((abs(f / USB - 1) for f in outputs), default=1)


def check(d: "Microcontroller") -> None:
    d.source = clock(d.clock)
    d.c_clock = []
    name, mhz = d.source.mpn, d.source.hertz / 1e6
    limit = d.chip.crystal_max if isinstance(d.source, Crystal) else XIN_MAX
    if not PLL_IN <= d.source.hertz <= limit:
        d.errors.append(f"{name}: {mhz:g} MHz. The {d.chip.name} takes {PLL_IN / 1e6:g} to {limit / 1e6:g} MHz from "
                        f"{'a crystal' if isinstance(d.source, Crystal) else 'an oscillator'}, if the PLLs are to work.")
    elif not d.no_usb:
        if (off := usb_error(d.source.hertz)) > USB_TOL:
            d.errors.append(f"{name}: no PLL setting makes 48 MHz for USB from {mhz:g} MHz. Use another one, or no_usb.")
        elif off > 1e-6:
            d.warnings.append(f"{name}: the PLL gets within {off * 1e6:.0f} ppm of 48 MHz for USB, not exactly there. USB "
                              f"allows {USB_TOL * 1e6:.0f} ppm, the tolerance of the part included.")
        if abs(d.source.hertz / BOOT - 1) > USB_TOL:
            d.warnings.append(f"{name}: {mhz:g} MHz. {d.chip.usb_boot}")
    if isinstance(d.source, Crystal):
        check_crystal(d, d.source)
        return
    low, high = d.source.supply
    if not low <= d.VDD <= high:
        d.errors.append(f"Oscillator {name} works from {low:g} to {high:g} V, not at {d.VDD:g} V.")
    d.c_clock = [cap(d.osc_cap)]
    d.check_rating(d.vdd_net, d.c_clock, d.VDD)


def check_crystal(d: "Microcontroller", xtal: Crystal) -> None:
    d.c_clock = [cap(c) for c in d.xtal_caps] or load_caps(xtal)
    if len(d.c_clock) != 2:
        d.errors.append(f"xtal_caps: give two, for XIN and XOUT, not {len(d.c_clock)}.")
        return
    if abs(load(d.c_clock) / xtal.load - 1) > LOAD_TOL:
        d.errors.append(f"Crystal {xtal.mpn} needs a load of {xtal.load * 1e12:g} pF and gets "
                        f"{load(d.c_clock) * 1e12:.1f} pF: {d.c_clock[0]} and {d.c_clock[1]} in series, plus "
                        f"{STRAY * 1e12:g} pF of the board.")
    if any(c.fields["Dielectric"] != "C0G" for c in d.c_clock):
        d.errors.append("xtal_caps: use C0G parts, others drift with temperature.")
    if xtal.mpn == RECOMMENDED:
        d.check_ohms("Crystal", d.r_xtal_part, 1e3, "Raspberry Pi's guide specifies 1 kOhm.")
    else:
        d.warnings.append(f"Crystal {xtal.mpn}: Raspberry Pi only recommends the {RECOMMENDED}, with 50 Ohm ESR and "
                          f"{d.r_xtal_part.spec.split()[0]} in series. This one has up to {xtal.esr:g} Ohm. Test that it "
                          f"starts over the temperature range.")


def summary(d: "Microcontroller") -> str:
    if isinstance(d.source, Crystal):
        return (f"  Crystal {d.source}: {load(d.c_clock) * 1e12:.1f} pF load, wants "
                f"{d.source.load * 1e12:g} pF")
    return f"  Oscillator {d.source} into XIN, XOUT is open"


# ---------------------------------------------------------------- drawing
def draw(d: "Microcontroller", s: Sheet, lx: float, xin: float, xout: float, clear: float) -> None:
    """The part of RUN above ends at x = clear, on the left."""
    if isinstance(d.source, Crystal):
        draw_crystal(d, s, d.source, lx, xin, xout)
    else:
        draw_oscillator(d, s, lx, xin, clear)
        s.no_connect(lx, xout)


def draw_crystal(d: "Microcontroller", s: Sheet, xtal: Crystal, lx: float, xin: float, xout: float) -> None:
    """Upright between XIN and XOUT. XOUT goes through its resistor. The load capacitors lie to the left."""
    x, middle, r = lx - 15.24, (xin + xout) / 2, lx - 7.62
    s.part(xtal, f"Y{d.ref_y}", x, middle, 270,
           {"Reference": Text(x + 1.27, xin + 1.35, 1.27, START), "Spec": Text(x + 4.7, xin + 1.35, justify=START),
            "Value": Text(min(x + 1.27, lx + 2.95 - 0.66 * len(xtal.mpn)), xin + 2.6, justify=START)}, "1234")
    s.wire((lx, xin), (x, xin))
    s.small_net(d.inner("XIN"), lx - 5.08, xin)
    s.wire((lx, xout), (r + 2.54, xout))
    s.small_net(d.inner("XOUT"), lx - 5.08, xout)
    s.resistor_flat(d.r_xtal_part, d.ref_r + (0 if d.run_tied else 1), r, xout)
    s.wire((r - 2.54, xout), (x, xout))
    s.small_net(d.inner("XTAL"), x + 0.635, xout)
    for i, (y, end) in enumerate(((xin, middle - 2.54), (xout, middle + 2.54))):
        s.wire((x, y), (x, end))
        s.junction(x, y)
        s.wire((x, y), (x - 2.54, y))
        s.cap_flat(d.c_clock[i], d.first_clock_cap + i, x - 5.08, y)
        s.wire((x - 7.62, y), (x - 10.16, y))
        s.rail("GND", x - 10.16, y, 270)
    s.wire((x - 2.54, middle), (x - 10.16, middle))
    s.rail("GND", x - 10.16, middle, 270)
    s.wire((x + 2.54, middle), (x + 5.08, middle))
    s.rail("GND", x + 5.08, middle, 90)


def draw_oscillator(d: "Microcontroller", s: Sheet, lx: float, xin: float, clear: float) -> None:
    """OUT is level with XIN. Enable is tied to the supply, with the capacitor next to it."""
    x = lx - 20.32
    left, tie = x - 10.16, x - 12.7
    at = min(x - 17.78, floor((clear - 3.81) / 1.27) * 1.27)        # room for the supply's symbol
    supply, gnd = xin - 2.54, xin + 7.62
    s.part(d.source, f"X{d.ref_y}", x, xin, 0,
           {"Reference": Text(x - 7.62, xin + 5.3, 1.27, START), "Spec": Text(x - 4.2, xin + 5.3, justify=START),
            "Value": Text(x - 7.62, xin + 6.9, justify=START)}, "1234")
    s.wire((lx, xin), (x + 10.16, xin))
    s.small_net(d.inner("XIN"), lx - 5.08, xin)
    s.wire((left, supply), (tie, supply), (at, supply), (at, supply + 2.54))
    s.junction(tie, supply)
    s.junction(at, supply)
    s.wire((left, xin), (tie, xin), (tie, supply))
    s.wire((at, supply), (at, supply - 2.54))
    s.rail(d.vdd_net, at, supply - 2.54)
    s.cap(d.c_clock[0], d.first_clock_cap, at, supply + 5.08, tight=True)
    s.wire((at, supply + 7.62), (at, gnd))
    s.rail("GND", at, gnd)
    s.wire((left, xin + 2.54), (tie, xin + 2.54), (tie, gnd))
    s.rail("GND", tie, gnd)
