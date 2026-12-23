# clock/oscillator

One folder per kind of output. The part number decides which one: look at `Output` in gigalib.

| Folder | Parts | Output | Circuit |
|---|---|---|---|
| [`CMOS/`](CMOS/) | Abracon ASE, ASD, and MEMS ASDMB, ASEMB, ASFLMB; 1.5 to 150 MHz | CMOS | bypass capacitors, enable, series resistor |
| [`ClearClock/`](ClearClock/) | Abracon AK1B, AK2, AK2A, AK3A, AX3, AK5, AK7, AX5, AX7; 74 to 713 MHz | LVPECL, LVDS, HCSL | the same, with the termination of the output type |

A part number in the wrong folder is refused with a message that names its output type.

## Find a part

```python
db.search(category="oscillator", filters={"Frequency": "156.25MHz", "Output": "LVDS", "Supply voltage": "3.3V"})
```

## What the templates have in common

- **Supply:** `--vdd` defaults to the part's nominal voltage; for a part with a range, such as 1.8 to 3.3 V, to the highest. **Pass `--vdd` for those parts,** or you get 3.3 V.
- **Enable:** wired so that the oscillator always runs. `--en-signal` brings the pin out instead. Some AX7 and AX5 parts are active low; the script knows and the summary says which level runs.
- **NC pins** are hidden in the symbols and stay open.

The circuit for another receiver than the oscillator's own standard is in [`../conversion/`](../conversion/).
