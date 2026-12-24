"""The top sheet, and the two that hold the halves of the ADS1299 with their supply filters."""
from collections.abc import Sequence
from typing import TYPE_CHECKING

import ads1299_analog as analog
import ads1299_digital as digital
from ads1299_gen import Ads1299
from board_filter import BoardFilter
from kicad_blocks import Block, Node, Sheet, gigalib_symbol, smallest_paper
from kicad_blocks.hierarchy import ROW, SheetPin, box_size, subsheet
from kicad_blocks.sheet import shift
from kicad_blocks.signals import bus_label, width
from kicad_filter import drawing as filters

if TYPE_CHECKING:
    from eegadc_gen import EegAdc

EDGE = 15.24                            # left end of the labels on the top sheet
TOP, SECOND, THIRD = 40.64, 71.12, 111.76       # of the boxes
ANALOG = (-24.13, 5.08)                 # how far the analog half moves from its place in the ADS1299 template
FILTER_X, FILTER_ROW, FILTER_PITCH = 180.34, 22.86, 34.29
UNDER = 153.67                          # the wire of the filter below the digital half


class Half(Block):
    """What the sheets of the two halves have in common."""

    PART = "ADS1299"

    def __init__(self, adc: Ads1299, ref_pwr: int) -> None:
        self.adc, self.ref_pwr = adc, ref_pwr

    def library_symbol(self) -> Node | None:
        return gigalib_symbol(self.adc.chip.symbol)

    def summary(self) -> str:
        return self.adc.summary()

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/U{self.adc.ref_u}"

    def paper(self, sheet: Sheet) -> str:
        return smallest_paper(sheet)


def supply_filter(f: BoardFilter, s: Sheet, x: float, row: float) -> None:
    with s.moved(x - filters.LEFT, row - filters.ROW):
        filters.draw(f, s)


class Analog(Half):
    KEY, WHAT = "eegadc_analog", "analog half"

    def __init__(self, adc: Ads1299, rails: Sequence[BoardFilter], ref_pwr: int) -> None:
        super().__init__(adc, ref_pwr)
        self.rails = rails

    def draw(self, sheet: Sheet) -> None:
        sheet.local |= {f.out_rail for f in self.rails}
        with sheet.moved(*ANALOG):
            analog.draw(self.adc, sheet)
        for i, f in enumerate(self.rails):
            supply_filter(f, sheet, FILTER_X, FILTER_ROW + FILTER_PITCH * i)


class Digital(Half):
    KEY, WHAT = "eegadc_digital", "digital half"

    def __init__(self, adc: Ads1299, rail: BoardFilter, ref_pwr: int) -> None:
        super().__init__(adc, ref_pwr)
        self.rail = rail

    def draw(self, sheet: Sheet) -> None:
        a = self.adc
        sheet.local.add(self.rail.out_rail)
        a.free_refs()                       # the digital half needs what the analog one leaves
        reach = max(max(12.7, width(f"{bus}.{pin}") + 2.54) + width(label) for bus, pin, label in (
            (a.bus, "DRDY_N", a.spi_bus()), (a.control_bus, "RESET_N", a.shared_bus())))
        first = len(sheet.items)
        digital.draw(a, sheet)
        dx = round(EDGE + reach + 5.08 + digital.HALF - a.x2, 4)
        for item in sheet.items[first:]:
            shift(item, dx, 0)
        sheet.xs[:] = [x + dx for x in sheet.xs]
        supply_filter(self.rail, sheet, 25.4, UNDER)


def draw_top(d: "EegAdc", s: Sheet, files: Sequence[str]) -> list[str]:
    """The boxes, with every label at the pin it belongs to. Returns the paths of the sheets."""
    a = d.adc
    s.aliases |= a.aliases()
    for m in d.muxes:
        s.aliases |= m.aliases()
    muxes = [([SheetPin(m.input_bus(), "input"), SheetPin(m.control_bus(), "input")], [SheetPin(m.output_bus(), "output")])
             for m in d.muxes]
    shared = [SheetPin(f"{d.electrodes}_{pin}", "passive") for pin in ("REF", "BIASIN", "BIASINV", "BIASREF")]
    out = [SheetPin(f"{d.electrodes}_BIASOUT", "passive")]
    control = [SheetPin(a.shared_bus(), "input"), SheetPin(d.clk_net, "input")]
    spi = [SheetPin(a.spi_bus(), "bidirectional")]

    def row(y: float, i: int) -> float:
        return round(y + ROW * (i + 1), 4)

    def labels(pins: list[SheetPin], x: float, y: float, turn: int, first: int = 0) -> None:
        for i, pin in enumerate(pins, first):
            if "{" in pin.name:
                bus_label(s, pin.name, "hierarchical", x, row(y, i), pin.shape, turn)
            else:
                s.wire((x, row(y, i)), (x + 2.54 * turn, row(y, i)))
                s.port(pin.name, "hierarchical", x + 2.54 * turn, row(y, i), output=turn > 0, shape=pin.shape)
                s.xs.append(x + (width(pin.name) + 5.08 if turn > 0 else 0))

    x = EDGE + 5.08 + max(width(pin.name) for left, _ in muxes for pin in left)
    paths = []
    for i, ((left, right), y) in enumerate(zip(muxes, (TOP, SECOND))):
        paths.append(subsheet(s, f"MUX_{1 + 4 * i}_{4 + 4 * i}", files[i], x, y, left, right, 2 + i))
        labels(left, x, y, -1)
    # the output buses stay apart: KiCad joins the members only through pins of the same name
    turn = x + max(box_size(*pins)[0] for pins in muxes) + 5.08
    far = turn + 7.62 + max(width(pin.name) for pin in shared) + 2.54
    inside = [SheetPin(a.bus_members(0), "input"), SheetPin(a.bus_members(1), "input"), *shared]
    line, from_second, second = row(TOP, 0), row(SECOND, 0), row(TOP, 1)
    s.bus_wire((x + box_size(*muxes[0])[0], line), (far, line))
    s.bus_wire((x + box_size(*muxes[1])[0], from_second), (turn - 2.54, from_second), (turn, from_second - 2.54), (turn, second + 2.54),
               (turn + 2.54, second), (far, second))
    paths.append(subsheet(s, "ANALOG", files[2], far, TOP, inside, out, 4))
    labels(shared, far, TOP, -1, 2)
    labels(out, far + box_size(inside, out)[0], TOP, 1)
    paths.append(subsheet(s, "DIGITAL", files[3], x, THIRD, control, spi, 5))
    labels(control, x, THIRD, -1)
    labels(spi, x + box_size(control, spi)[0], THIRD, 1)
    return paths
