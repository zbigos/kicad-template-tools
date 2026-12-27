"""Which signal drives which LED."""
from typing import Any

import pytest
from netlist import nets

from kicad_blocks.symbols import gigalib_symbol, library_pins
from led_gen import Leds


def driven(design: Leds) -> dict[str, int]:
    """Signal name -> designator of the LED it switches, followed through resistor and transistor."""
    text = design.schematic()
    found = nets(text)
    leds = {pin.split(".")[0] for pins in found.values() for pin in pins if pin.startswith("D")}
    symbol: Any = gigalib_symbol(design.fet.symbol)
    pins = {(p.unit, p.name[0]): p.number for p in library_pins(symbol)}
    out: dict[str, int] = {}
    for k in range(design.leds):
        q, unit, half = design.ref_q + k // 2, 1 + k % 2, "AB"[k % 2]
        gate = found[f"Q{q}{half}_G"]
        assert f"Q{q}.{pins[unit, 'G']}" in gate
        series = next(p.split(".")[0] for p in gate if p.startswith("R"))
        signal = next(name for name, on in found.items()
                      if name.startswith(design.bus) and any(p.startswith(f"{series}.") for p in on))
        drain = f"Q{q}.{pins[unit, 'D']}"
        cathode = next(on for on in found.values() if drain in on)
        led = next(ref for ref in leds if any(p.startswith(f"{ref}.") for p in cathode))
        out[signal] = int(led[1:])
    return out


@pytest.mark.parametrize("ref_d", [1, 9])
def test_signals_follow_the_designators(ref_d: int) -> None:
    assert driven(Leds(leds=8, ref_d=ref_d)) == {f"LED{n}": n for n in range(ref_d, ref_d + 8)}


def test_first_still_counts_from_where_it_is_told() -> None:
    assert driven(Leds(leds=8, first=0)) == {f"LED{n}": n + 1 for n in range(8)}


def test_order_still_picks_the_signals() -> None:
    design = Leds(order=["2", "1", "4", "3"])
    assert driven(design) == {"LED2": 1, "LED1": 2, "LED4": 3, "LED3": 4}
