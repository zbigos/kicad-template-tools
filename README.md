# kicad-template-tools

Scripts that generate ready-made KiCad 10 schematic blocks. You give the requirements (voltage, current, parts); a script checks them against the datasheet and writes a schematic, or explains why the design is not valid.

Resistors, capacitors, inductors and LDOs are real part numbers from [gigalib](https://github.com/zbigos/kicad-gigalib). Ratings, footprints and symbols are read from there.

## Find a template

| Path | Template | Input | Output |
|---|---|---|---|
| [`analog/adc/ADS1299`](analog/adc/ADS1299/) | EEG front end: supplies, input filters, reference electrode, bias drive, clock, SPI bus | ADS1299, -4 or -6, 5 V single or ±2.5 V, 1.8 to 3.6 V | 4, 6 or 8 channels on an SPI bus |
| [`analog/mux/TMUX1109`](analog/mux/TMUX1109/) | 4:1 input multiplexer in front of an ADS1299, with a TVS diode, R and C at every input | channels, 5 V single or ±2.5 V | 8 to 32 inputs on the P inputs of 2 to 8 channels |
| [`clock/buffer/LMK1C110x`](clock/buffer/LMK1C110x/) | TI LMK1C1106, LMK1C1108 clock fan-out, 1:6 or 1:8 | an LVCMOS clock, output names | the same clock on up to 8 nets |
| [`clock/crystal/ABM`](clock/crystal/ABM/) | crystal with load capacitors, Rs and 1M | crystal part number | XIN, XOUT |
| [`clock/oscillator/CMOS`](clock/oscillator/CMOS/) | CMOS oscillator | oscillator part number, 1.8 to 3.3 V | one clock |
| [`clock/oscillator/ClearClock`](clock/oscillator/ClearClock/) | LVPECL, LVDS or HCSL oscillator with its termination | oscillator part number, 1.8 to 3.3 V | a differential clock |
| [`clock/conversion/Differential`](clock/conversion/Differential/) | converter between LVPECL, LVDS, HCSL and CML | a differential clock | the same clock in another standard |
| [`clock/conversion/LVCMOS`](clock/conversion/LVCMOS/) | LVCMOS clock to a differential, crystal or lower-voltage input | LVCMOS clock | a clock that fits the input |
| [`connector/optical/sfp`](connector/optical/sfp/) | one, two or four SFP or SFP+ ports | kind, number of ports, 3.3 V | connectors, cage, filters for VccT and VccR, pull-ups, two buses per port |
| [`fpga/xilinx/artix7`](fpga/xilinx/artix7/) | Artix-7 supply pins and decoupling | device, VCCO of each bank, GTP supplies | rails wired, UG483 and UG482 capacitors |
| [`fpga/xilinx/artix7_io`](fpga/xilinx/artix7_io/) | the I/O banks of an Artix-7: memory, links, clocks, plain I/O | `pinout.csv` from [xilinx-ballout-tools](https://github.com/zbigos/xilinx-ballout-tools) | every I/O bank with a bus, net classes and a box per interface, VREF, crosses on unused pins |
| [`mcu/raspberry-pi/rp2040`](mcu/raspberry-pi/rp2040/) | RP2040 microcontroller | what each GPIO is used for | supplies, crystal or oscillator, USB and SWD wired, flash on a bus |
| [`mcu/raspberry-pi/rp2350`](mcu/raspberry-pi/rp2350/) | RP2350A, RP2350B, RP2354A, RP2354B | part, what each GPIO is used for | the same, and the core regulator |
| [`memory/dram/ddr3_x8`](memory/dram/ddr3_x8/) | one to four DDR3 x8 chips on a channel | DQ range of each chip | chips wired, address as buses |
| [`memory/flash/qspi_flash`](memory/flash/qspi_flash/) | quad SPI flash, 8 pins | part number (Winbond, GigaDevice, ISSI, Macronix) | flash on a bus with its capacitor |
| [`power/filter/passive`](power/filter/passive/) | supply filter: RC, LC, ferrite bead, damped, multi-stage, common mode choke. A calculator picks topology and parts | a rail, its current, the attenuation needed | the filtered rail, a plot of the response |
| [`power/linear/LM1117`](power/linear/LM1117/) | LDO, 800 mA | up to 15 V | 1.8 to 13.8 V |
| [`power/linear/LM3480`](power/linear/LM3480/) | LDO, 100 mA | up to 30 V | 3.3, 5, 12 or 15 V |
| [`power/linear/TLV1117`](power/linear/TLV1117/) | LDO, 800 mA | up to 15 V | 1.5 to 13.8 V |
| [`power/linear/TLV767`](power/linear/TLV767/) | LDO, 1 A | 2.5 to 16 V | 0.8 to 14.6 V |
| [`power/linear/TPS51200DRC`](power/linear/TPS51200DRC/) | DDR termination (VTT, VREF), sinks and sources 3 A | 1.1 to 3.5 V, plus 3.3 V | 0.5 to 1.8 V |
| [`power/linear/TPS7A20`](power/linear/TPS7A20/) | low-noise LDO, 300 mA | 1.6 to 6 V | 0.8 to 5.5 V |
| [`power/linear/TPS7A3001DGN`](power/linear/TPS7A3001DGN/) | negative LDO, 200 mA, low noise | -3 to -35 V | -1.18 to -33 V |
| [`power/linear/TPS7A3301RGW`](power/linear/TPS7A3301RGW/) | negative LDO, 1 A, low noise | -3 to -35 V | -1.18 to -33.2 V |
| [`power/linear/TPS72301DBV`](power/linear/TPS72301DBV/) | negative LDO, 200 mA | -2.7 to -10 V | -1.186 to -10 V |
| [`power/linear/LM2991S`](power/linear/LM2991S/) | negative LDO, 1 A, ON/OFF | -4 to -26 V | -3 to -24 V |
| [`power/switching/AP61300Z6-7`](power/switching/AP61300Z6-7/) | buck, 3 A, 2.2 MHz | 2.4 to 5.5 V | 0.6 to 3.6 V |
| [`power/switching/AP63356DV-7`](power/switching/AP63356DV-7/) | buck, 3.5 A, 450 kHz (AP63356 or AP63357) | 3.8 to 32 V | 0.8 to 31 V |
| [`power/switching/AP63356DV-7_inverting`](power/switching/AP63356DV-7_inverting/) | inverting buck-boost (AP63356 or AP63357) | 3.8 V up, VIN + output <= 32 V | -0.8 V down |
| [`power/switching/MAX20408AFOE`](power/switching/MAX20408AFOE/) | buck, 8 A, 2.1 MHz | 3 to 36 V | 0.8 to 6 V |
| [`power/switching/SiC43x`](power/switching/SiC43x/) | buck, 8, 12 or 24 A (Vishay SiC431, SiC437, SiC438), 300 kHz to 1 MHz | 3 to 24 or 28 V | 0.6 to 20 V |
| [`power/switching/SiC46x`](power/switching/SiC46x/) | buck, 2 to 12 A (Vishay SiC448, SiC461-464, SiC471-474), external ripple | 5 to 45, 55 or 60 V | 0.8 V up |
| [`power/switching/SiC466`](power/switching/SiC466/) | buck, 2 to 12 A (Vishay SiC466-469, SiC476-479) | 5 to 55 or 60 V | 0.8 to 15 V |
| [`power/switching/SiC45x`](power/switching/SiC45x/) | PMBus buck, 12 to 40 A (Vishay SiC450, SiC451, SiC453, SiC454) | 4.5 to 20 V | 0.6 to 12 V |
| [`usb/bridge/FT232H`](usb/bridge/FT232H/) | USB 2.0 Hi-Speed to FIFO, UART or JTAG, with EEPROM | mode; 3.3 V, 5 V or VBUS | the FIFO, UART or JTAG on a bus |
| [`usb/receptacle/UJ20-C`](usb/receptacle/UJ20-C/) | USB-C receptacle, USB 2.0, with TVS and ESD diodes | 5 to 20 V | VBUS, CC1 and CC2, one USB pair |
| [`usb/pd/TPS25730S`](usb/pd/TPS25730S/) | USB-C power delivery sink with two N-MOSFETs | voltage and current to ask for | 5 to 20 V, up to 5 A |

Clocks: [`clock/README.md`](clock/README.md) helps to pick the right one.

## Quick start

Python 3.11 or newer, no packages to install. Clone gigalib next to this repository, or set `GIGALIB_DIR` to an existing clone.

```sh
git clone https://github.com/zbigos/kicad-gigalib
cd kicad-template-tools
python3 power/switching/AP61300Z6-7/ap61300_gen.py --vout 1.8 -o buck_1v8.kicad_sch
```

In KiCad, install gigalib's footprint libraries under their folder names. Its README explains how. The symbols are embedded in the generated schematic.

## Layout

```
<domain>/<type>/<part number>/    one template: script, README, example schematic and picture
<domain>/<type>/<package>/        code shared by the templates of that type
common/                           code shared by all templates
tests/                            checks that CI runs
```

Every level has a README. AI agents: read [AGENTS.md](AGENTS.md) first. To add or change a template, see [CONTRIBUTING.md](CONTRIBUTING.md).
