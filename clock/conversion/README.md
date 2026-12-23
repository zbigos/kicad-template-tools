# clock/conversion

Resistors and capacitors that connect a clock to an input it doesn't fit directly. The clock can come from any chip, connector or oscillator.

| Folder | From | To | Coupling |
|---|---|---|---|
| [`Differential/`](Differential/) | LVPECL, LVDS, HCSL, LP-HCSL, CML | LVPECL, LVDS, HCSL, CML | AC |
| [`LVCMOS/`](LVCMOS/) | LVCMOS | a differential input, a crystal input, or LVCMOS of a lower voltage | DC; AC for the crystal input |

These blocks have no IC. Their inner nets are named after `--out-net`, so give every copy its own `--in-net` and `--out-net`. With the default names, two copies on one sheet are connected to each other.

What resistors can't do is listed in [`../README.md`](../README.md#pick-a-generator).
