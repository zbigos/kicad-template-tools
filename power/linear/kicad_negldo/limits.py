"""What a datasheet says about a negative regulator. Voltages are magnitudes."""
from typing import NamedTuple


class Pinout(NamedTuple):
    """Pin numbers. The first of a name is drawn; the rest are stacked under it."""
    in_: tuple[str, ...]
    en: str
    out: tuple[str, ...]
    fb: str
    gnd: tuple[str, ...]
    nr: str = ""
    nc: tuple[str, ...] = ()


class Limits(NamedTuple):
    value: str                      # orderable part number
    footprint: str
    pins: Pinout
    vin: tuple[float, float]        # input, operating
    vout: tuple[float, float]       # output, adjustable
    iout: float                     # A
    dropout: float                  # V, maximum at full load over temperature
    vref: float
    vref_tol: float                 # over temperature
    i_fb: float                     # A, maximum
    rbot_max: float                 # ohm
    i_divider: float                # A, least current through the divider
    cin: tuple[float, float]        # F, least and most recommended (0: no limit)
    cout: tuple[float, float]
    theta_ja: float                 # C/W, JEDEC board
    tj_max: float
    en_pin: str                     # name on the symbol
    en_high_is_off: bool            # EN tied to GND rather than to the input
    en_note: str                    # what a signal on EN must do
    nr_max: float = 0.0             # F, largest capacitor on NR
    t_ss: float = 0.0               # start-up, seconds per farad on NR
    cff_max: float = 0.0            # F
    tau_ff_max: float = 0.0         # s, CFF x Rtop
    needs_esr: tuple[float, float] | None = None    # ohm, output capacitor
