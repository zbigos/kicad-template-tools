# clock

Everything between a clock source and the pin that needs it: crystals, oscillators, and converters from one signal standard to another.

## Pick a generator

Answer two questions: what makes the clock, and what does the receiving pin accept?

| The clock comes from | The receiving pin is | Use |
|---|---|---|
| a crystal | a chip's XIN / XOUT pins | [`crystal/ABM`](crystal/ABM/) |
| an oscillator with one CMOS output | a CMOS input of the same voltage | [`oscillator/CMOS`](oscillator/CMOS/) |
| an oscillator with LVPECL, LVDS or HCSL outputs | an input of the **same** standard | [`oscillator/ClearClock`](oscillator/ClearClock/) |
| the same | an input of **another** standard | [`oscillator/ClearClock`](oscillator/ClearClock/) with `--coupling open`, then [`conversion/Differential`](conversion/Differential/) |
| any chip with LVPECL, LVDS, HCSL, LP-HCSL or CML outputs | LVPECL, LVDS, HCSL or CML | [`conversion/Differential`](conversion/Differential/) |
| any LVCMOS output, or an oscillator with one | a differential input | [`conversion/LVCMOS`](conversion/LVCMOS/) with `--sink differential` |
| the same | the XIN pin of a chip, instead of a crystal | [`conversion/LVCMOS`](conversion/LVCMOS/) with `--sink crystal` |
| the same | an LVCMOS input of a lower voltage | [`conversion/LVCMOS`](conversion/LVCMOS/) with `--sink lvcmos` |

**Not possible with resistors and capacitors, so there is no generator for it:**

- a differential clock into an LVCMOS input. It needs a receiver chip.
- LVCMOS up to a higher voltage. It needs a level translator.
- a signal that is not a steady clock through the differential converters. They are AC coupled, so data, resets and gated clocks don't pass.

## Before you run anything

Find these in the datasheet of the **receiving** chip, or ask the user. The generators can't know them, and a wrong guess gives a circuit that looks right and doesn't work.

1. **Which standard does the input accept, and at which supply?** "Differential input" in a pin table is not enough.
2. **What is already inside the input?** That is the `--receiver` option:

   | Datasheet of the receiver says | `--receiver` |
   |---|---|
   | nothing about termination or bias | `bare`, the default |
   | internally biased, or AC coupling required, but an external 100 ohm is shown | `biased` |
   | internal 100 ohm (or 2 x 50 ohm) termination **and** internal bias | `complete` |

   Reference clock inputs of FPGA transceivers, such as MGTREFCLK of the Xilinx 7 series, are `complete`: they only want the capacitors.
3. **For a crystal: the gm of the chip's oscillator,** and whether the chip already has the feedback resistor and the load capacitors inside. Many microcontrollers have the resistor.

## The standards in numbers

Typical values, each line against GND. The converters use this table.

| Standard | Common mode | Swing | Needs at the driver | Termination |
|---|---|---|---|---|
| LVPECL | VCC - 1.3 V | 800 mV | a DC path to GND or VTT, always | 50 ohm to VCC - 2 V |
| LVDS | 1.2 V | 350 mV | nothing | 100 ohm between the lines |
| HCSL | 0.35 V | 700 mV | 50 ohm to GND, always | the same 50 ohm |
| LP-HCSL | 0.35 V | 700 mV | nothing but Rs | none |
| CML | VCC - 0.2 V | 400 mV | 50 ohm to VCC, often inside | 50 ohm to VCC, often inside |

LP-HCSL is push-pull HCSL ("low power"). It looks the same to the receiver, but resistors to GND at the driver are wrong for it. The driver's datasheet says which one it is.

## Combine blocks

Two blocks are connected when a net has the same name. Give the second block the first one's output name, and free designators.

An LVPECL oscillator into an HCSL input:

```sh
python3 oscillator/ClearClock/clearclock_gen.py --mpn AX3PAF1-100.0000 --coupling open --out-net OSC -o osc.kicad_sch
python3 conversion/Differential/diffconv_gen.py --source lvpecl --sink hcsl --in-net OSC --out-net REFCLK \
    --ref-r 10 --ref-c 10 --ref-pwr 120 -o conv.kicad_sch
```

`OSC_P` and `OSC_N` leave the first block and enter the second.

## What all clock generators have in common

- **`_P` and `_N`:** for a pair you give the name without the ending. `--out-net REFCLK` makes `REFCLK_P` and `REFCLK_N`.
- **Label types:** `local` connects inside one sheet, `hierarchical` to the sheet above, `global` everywhere.
- **Resistor options** take a gigalib part number or a value: `100R`, `4k99`, `1M`. `auto` in `--help` means that the script works it out. `none` leaves an optional resistor out.
- **`--net-class`** puts a net class directive on both lines of a pair and a box around them. The class itself, with its 100 ohm rules, has to be made in the board setup.
- **Notes on the sheet** say what goes next to the driver and what next to the receiver. This matters: a termination at the wrong end does not work.
- **Swings are typical values.** The scripts work out what about arrives at the receiver and warn if it is doubtful. They don't replace the two datasheets.

| Folder | Contents |
|---|---|
| [`crystal/`](crystal/) | crystals with their load capacitors |
| [`oscillator/`](oscillator/) | oscillators with supply, enable and termination |
| [`buffer/`](buffer/) | fan-out buffers: one LVCMOS clock to several receivers |
| [`conversion/`](conversion/) | circuits between two signal standards |
| `kicad_clock/` | code they share; its `__init__.py` says what is in which file |
