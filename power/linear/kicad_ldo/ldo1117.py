"""What the TLV1117 and the LM1117 have in common: an NPN pass element, a reference between OUT
and ADJ, and an output capacitor that must have some ESR."""
from dataclasses import dataclass, field

from .options import Adjustable


@dataclass
class Ldo1117(Adjustable):
    VIN_MAX, IOUT_MAX = 15.0, 0.8
    CIN_MIN, COUT_MIN = 0.0, 10e-6
    VREF, VOUT_MAX, REF_ON_TOP = 1.25, 13.8, True
    R_DEFAULT = "120R"
    I_DIVIDER_MIN = 5e-3                    # minimum load current, max

    package: str = "DCY"
    input_caps: list[str] = field(default_factory=lambda: ["GRM21BR61E106KA73L"])

    @property
    def industrial(self) -> bool:
        return self.ic.coldest <= -40

    def dropout(self, amps: float) -> float:
        for limit, commercial, industrial in ((0.1, 1.2, 1.3), (0.5, 1.25, 1.35)):
            if amps <= limit:
                return industrial if self.industrial else commercial
        return 1.4 if self.industrial else 1.3

    def ground_current(self) -> float:
        """Max. Adjustable parts have no ground pin; it then covers the current of the divider."""
        return 15e-3 if self.industrial else 10e-3

    def set_output(self) -> None:
        super().set_output()
        self.notes.append(f"Output capacitor: ESR {self.ESR_MIN:g} to {self.esr_max:g} ohm")
