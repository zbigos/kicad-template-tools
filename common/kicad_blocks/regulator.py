"""Base class of the regulators: net names, dividers, and checks that apply to any of them."""
from .block import Block
from .parts import Cap, Divider, Resistor, pick_resistor, resistor
from .sheet import Sheet
from .values import E96, DesignError, fmt_ohms, nearest


class Regulator(Block):
    """The checks add to self.errors, self.warnings and self.report."""

    ref_u: int
    r_case: str
    ambient: float
    out_rail: str
    errors: list[str]
    warnings: list[str]
    report: list[str]

    def stop_on_errors(self) -> None:
        if self.errors:
            raise DesignError(self.errors)

    def net(self, name: str) -> str:
        """A signal of this block for use elsewhere, e.g. EN_3V3. Unique per output, so that two
        blocks on one sheet are not connected by their labels."""
        return f"{name}_{self.out_rail.lstrip('+')}"

    def inner_net(self, name: str) -> str:
        """A net that never leaves the block, e.g. U12_SW_3V3."""
        return f"U{self.ref_u}_{self.net(name)}"

    def divider(self, what: str, vref: float, target: float, tol: float, top: str | float | None,
                bottom: str | float | None, default_bottom: str, fixed_top: bool = False,
                names: tuple[str, str] = ("Rtop", "Rbot"), least: float = 1e3) -> Divider:
        """Complete and verify a divider that puts vref on its tap at `target` volts.

        `fixed_top` says which side is given, for the message: the target or the tap.
        `names` are for the messages too. Swap them if vref is across the upper resistor.
        `least` is the smallest resistor, in ohm, that isn't taken for a mistake."""
        def error(t: Resistor, b: Resistor) -> float:
            return abs(vref * Divider(t, b).gain / target - 1)
        ratio = target / vref - 1
        if top is None:
            low = resistor(default_bottom if bottom is None else bottom, self.r_case)
            high = pick_resistor(low.ohms * ratio, lambda r: error(r, low), tol, self.r_case)
        else:
            high = resistor(top, self.r_case)
            low = (pick_resistor(high.ohms / ratio, lambda r: error(high, r), tol, self.r_case)
                   if bottom is None else resistor(bottom, self.r_case))
        d = Divider(high, low)
        if error(high, low) > tol:
            got, wanted = (target / d.gain, vref) if fixed_top else (vref * d.gain, target)
            self.errors.append(
                f"{what}: {names[0]}={high}, {names[1]}={low} gives {got:.3f} V, wanted {wanted:.3f} V "
                f"({100 * (got / wanted - 1):+.1f} %, limit {100 * tol:.1f} %). With that {names[1]} use "
                f"{names[0]}={fmt_ohms(nearest(E96, low.ohms * ratio))}.")
        for name, r in zip(names, (high, low)):
            if not least <= r.ohms <= 10e6:
                self.errors.append(f"{what}: {name}={fmt_ohms(r.ohms)} is outside the sane "
                                   f"{fmt_ohms(least).removesuffix('R')}..10M range.")
        return d

    def check_cap_voltage(self, what: str, c: Cap, vmax: float) -> None:
        if c.volts < vmax:
            self.errors.append(f"{what} {c}: rated {c.volts:g} V but sees {vmax:.2f} V.")
        elif c.volts < 1.5 * vmax:
            self.warnings.append(f"{what} {c}: {c.volts:g} V rating leaves under 50 % margin "
                                 f"on {vmax:.2f} V; expect heavy DC-bias loss.")

    def seed(self, project: str) -> str:
        return f"{self.KEY}/{project}/{self.out_rail}/U{self.ref_u}"

    def paper(self, sheet: Sheet) -> str:
        if min(sheet.xs) < 15 or max(sheet.xs) > 400:
            raise DesignError(["Too many capacitors to fit on the sheet."])
        return "A4" if max(sheet.xs) < 285 else "A3"
