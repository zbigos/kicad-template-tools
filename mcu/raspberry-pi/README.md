# mcu/raspberry-pi

| Folder | Chips |
|---|---|
| [`rp2040/`](rp2040/) | RP2040: 30 GPIOs |
| [`rp2350/`](rp2350/) | RP2350A, RP2354A: 30 GPIOs. RP2350B, RP2354B: 48 GPIOs. The RP2354 have 2 MB of flash inside |

They have the same options for GPIOs, labels, USB, reset and debug, and name their nets the same way. The code for that is in [`kicad_rp/`](kicad_rp/).

## Adding a chip

Describe it as a `Chip` (pin numbers, rows of the symbol, footprint), derive a class from `Microcontroller` and write what differs: the core supply, with its checks and its drawing. Add the folder to `mypy_path` in `pyproject.toml` and to `tests/helpers.py`, and the template to `tests/test_drawing.py`.
