# Artix-7 pins

The I/O banks of an Artix-7, drawn from a pinout. You plan the pinout with [xilinx-ballout-tools](https://github.com/zbigos/xilinx-ballout-tools), and this script turns its `pinout.csv` into a schematic:

- every I/O bank is a unit, with its pins sorted by interface instead of by number
- every interface has its own bus, a net class directive on each wire, and a box
- all clock inputs of the I/O banks share one bus
- VREF pins that are needed get a power symbol and their capacitors
- every I/O pin that isn't assigned gets a cross
- the transceivers and configuration are placed as KiCad draws them, [for you to wire](#transceivers-and-configuration)

![Default schematic](artix7_io_pins.png)

```sh
ballout plan board.yaml -o out                                          # in xilinx-ballout-tools
python3 artix7_io_gen.py --pinout out/pinout.csv --names ddr3=CH0 -o fpga_io.kicad_sch
python3 artix7_io_gen.py                                                # the example in this folder
```

```python
from artix7_io_gen import Pins
fpga = Pins(pinout="out/pinout.csv", names=["ddr3=CH0"], banks=["34", "35"])
print(fpga.summary())
fpga.write("fpga_ddr3.kicad_sch")
```

The supply pins and their capacitors come from [`artix7`](../artix7/). See [Symbol](#symbol).

## Options

This is the complete list. In Python the same names are fields of `Pins`, with underscores. MPN means a gigalib part number.

| Option | Default | Notes |
|---|---|---|
| `--pinout` | [`example_pinout.csv`](example_pinout.csv) | `pinout.csv` from `ballout`. The example is planned from [`example.yaml`](example.yaml) |
| `--part` | XC7A100T-2FGG484I | full part number, any Artix-7 that KiCad has a symbol for. It has to be the one of the pinout |
| `--names` | block names in capitals | `block=NAME`, separated by spaces. The name of its bus and net classes: `ddr3=CH0` |
| `--label` | global | type of all labels: `local`, `hierarchical` or `global` |
| `--labels` | none | another type for some interfaces, by their name: `CH0=local RX=hierarchical` |
| `--clock-bus` | CLK | name of the bus with the clock inputs |
| `--long-labels` | off | writes the members out in the bus labels, so that no bus aliases are needed |
| `--no-netclasses` | off | leaves out the net class directives. The boxes stay |
| `--banks` | all | draws only these, to spread the FPGA over several sheets: `34 35`. A quad goes by its number (`216`), configuration is `0` |
| `--open-unused` | off | leaves unused pins open instead of putting a cross on them |
| `--vref-net` | from the I/O standard (`VREF_0V675`) | reference, the same name as in the TPS51200 and DDR3 templates |
| `--internal-vref` | none | banks with internal VREF; their VREF pins count as unused. Not needed if the pinout has signals on them |
| `--vref-cap` | GCM155R71C473KA37D (47 nF) | MPN, one is placed per VREF pin. 22 to 470 nF |
| `--symbol-lib` | the copy in [`artix7/symbols/`](../artix7/symbols/) | KiCad's `FPGA_Xilinx_Artix7` library |
| `--footprint` | `Package_BGA:Xilinx_<package>` | |
| `--ref-u` | 1 | designator of the FPGA |
| `--ref-c` | 1 | first capacitor |
| `--ref-pwr` | 1 | first `#PWR` symbol. Give each sheet its own range |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `artix7_io_pins.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Interfaces

The script reads the columns `port`, `ball`, `block`, `role`, `dir` and `iostandard`. The role decides how a block is drawn. With a block called `rx`:

| Block in the spec | Bus | Nets | Net classes |
|---|---|---|---|
| `dram`, each byte | `CH0{DDR3_B0}` | `CH0.DQ0`, `CH0.DQS0_P`, `CH0.DM0` | `DDR3_CH0_B0`, `DDR3_CH0_B0_DQS` |
| `dram`, address and control | `CH0{DDR3}` | `CH0.A0`, `CH0.BA0`, `CH0.CK_P`, `CH0.RAS_N` | `DDR3_CH0_ADDR`, `DDR3_CH0_CK` |
| `ioserdes` | `RX{LINK8}` | `RX.D0_P`, `RX.D0_N`, `RX.CLK_P` | `RX`, `RX_CLK` |
| `qspi` | `QSPI{FLASH}` | `QSPI.DQ0`, `QSPI.CS_N` | `QSPI` |
| `gpio` | none, a label per net | `UART_TX`, `LED0` | only for differential pairs: `BOARD_DIFF` |
| every clock input | `CLK{CLOCKS}` | `CLK.CLK100`, `CLK.SYNC_P` | `CLK`, `CLK_DIFF` |

- **Memory** has the names of [`ddr3_x8`](../../../memory/dram/ddr3_x8/). Give that template the same `--channel`, and `--dq-type global`.
- **Clock inputs** are oscillators and the memory controller's clock. They go to a clock generator, so they share a bus. A clock that comes with data stays with its link.
- **An interface on several banks** gets a box in each, all with the same bus label.
- **To add an interface**, write a function in [`interfaces.py`](interfaces.py) that returns its groups. The drawing needs no change.

**Net classes.** The directives assign the nets to classes. Define the classes and their rules (width, gap, length) in the board setup; the summary lists the names.

**Bus aliases.** `DDR3_B0`, `LINK8` and so on stand for lists of members. KiCad 10 keeps them in the project, so a pasted block comes without them. The summary prints them: add them once per project, under Schematic Setup > Bus Alias Definitions, or use `--long-labels`. A written `.kicad_sch` includes them. Links with the same number of lanes share one.

How the labels connect to other sheets is described in [`ddr3_x8`](../../../memory/dram/ddr3_x8/).

An I/O pin without a signal gets a cross. The VREF pins of a bank with DDR3 inputs get `VREF_0V675` and a capacitor each.

## Transceivers and configuration

These units keep the pins where KiCad has them, and nothing is connected: no buses, crosses or GND. The summary says how many pins of the pinout are on them. Only the supply pins are taken out, and MGTRREF is moved to the quad it belongs to.

What to connect:

- **QSPI:** the flash comes from [`qspi_flash`](../../../memory/flash/qspi_flash/). CCLK is a configuration pin. `QSPI.CCLK` is already a member of the flash's bus.
- **Reference clocks:** `CLK.GTP_REFCLK_P` and `_N` are already members of the clock bus.
- **Unused transceivers:** receivers to GND, transmitters and reference clocks open.
- **MGTRREF:** 100 Ohm 1 % to MGTAVTT, or GND if no transceiver is used at all.
- **Mode straps, JTAG and the other configuration pins:** see UG470.

## Symbol

`a7_board:<device>-<package>_io`, made from KiCad's own symbol. Its units have the numbers they have in [`artix7`](../artix7/), so both can be parts of one FPGA: the supply unit from there, all others from here. Give both the same `--part`, `--footprint` and `--ref-u`.

The symbol depends on the pinout. If the pinout changes, generate all sheets of the FPGA again.

## Checks

All of these are errors:

- column missing in the pinout, port without block or role, port or ball listed twice
- ball that the part doesn't have, or that is a supply pin
- two pins with the same net name (the ones left for you to wire included), inputs with different VREF voltages in one bank
- unknown name in `--names`, `--labels`, `--banks` or `--internal-vref`
- VREF capacitor outside of 22 to 470 nF

**The pinout itself is not checked.** `ballout check` does that, and Vivado has the last word.

## Not covered

- **Other families** and DDR4. A second rank of DDR3.
- **Bank voltages.** Set them in [`artix7`](../artix7/); the report of `ballout` lists them.
- **Total capacitance on VREF.** A TPS51200 allows less than 470 nF, all capacitors together: its own 100 nF, those at the memory chips and the ones here.
- **Parts around the FPGA:** AC coupling of the transceivers, the flash, pull-ups, termination of the address bus.

## Sources

AMD UG483 v1.14, VREF Stabilization Capacitors; UG482 v1.9, Tables 5-4 to 5-6 (unused transceivers); KiCad symbol library 7.0.11.
