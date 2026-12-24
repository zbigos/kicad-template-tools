# SFP and SFP+ ports

One, two or four SFP or SFP+ ports in one cage. Each port has its connector, an inductor and capacitors for VccT and the same for VccR, and pull-ups. The signals leave on two buses per port.

![Default schematic](sfp_ports.png)

```sh
python3 sfp_gen.py                                      # the example in this folder
python3 sfp_gen.py --kind sfp+ --ports 2 -o uplinks.kicad_sch
python3 sfp_gen.py --ports 4 --ref-j 10 --ref-l 10 --ref-r 40 --ref-c 60 -o sfp4.kicad_sch
python3 sfp_gen.py --ports 2 --control-label hierarchical --control TX_FAULT LOS PRESENT_N SCL SDA GND GND GND
```

```python
from sfp_gen import SfpPorts
sfp = SfpPorts(kind="sfp+", ports=4, ref_j=10, l_tx="IHLP2020CZEK4R7M01", l_rx="IHLP2020CZEK4R7M01")
print(sfp.summary())
sfp.write("sfp4.kicad_sch")
```

## Connector and cage

| `--ports` | `--kind sfp`, up to 6 Gb/s: UE75-A20-3000T | `--kind sfp+`, up to 16 Gb/s: UE76-A20-3000T |
|---|---|---|
| 1 | U77-A1118-200T | U77-A1618-2001 |
| 2 | U77-A2114-200T | U77-A261M-2081 |
| 4 | U77-A4114-2001 | U77-A461M-2081 |

All are Amphenol's. TE's 2007198-1, 2007263-1 and 2007132-1 fit the same boards as the SFP+ cages with 1, 2 and 4 ports: `--cage 2007263-1`. The SFP cages with 2 and 4 ports have other holes. To list all: `db.search(category="sfp_cage")` and `category="sfp_connector"`, see [AGENTS.md](../../../AGENTS.md#finding-parts).

**On the board:** put the cage and the first connector on the same point, with the same rotation. The next connectors follow at 14.25 mm. The footprints are made for this.

## Options

This is the complete list. In Python the same names are fields of `SfpPorts`, with underscores. MPN means a gigalib part number, and `2xMPN` repeats one.

| Option | Default | Notes |
|---|---|---|
| `--ports` | 1 | 1, 2 or 4 |
| `--kind` | sfp | `sfp` or `sfp+`: which connector and cage |
| `--connector` | by the kind | MPN, see above |
| `--cage` | by the kind and the number of ports | MPN, see above |
| `--bus` | `SFP{n}` | name of a port's buses. `{n}` is the number of the port. The nets are `SFP1.TD_P` and so on |
| `--first-port` | 1 | number of the first port |
| `--data` | `TD_P TD_N RD_P RD_N` | names for TD+, TD-, RD+, RD-. KiCad only routes two nets as a pair if they end in P and N, or in + and - |
| `--control` | `TX_FAULT RX_LOS MOD_ABS SCL SDA TX_DISABLE RS0 RS1` | names for these eight pins, in this order. `-` leaves a pin out of the bus, `GND` ties it to GND (only the last three) |
| `--data-alias` | SFP_DATA | bus alias of the data pairs |
| `--control-alias` | SFP_CTL | bus alias of the control signals |
| `--data-label` | global | label of the data bus: `local`, `hierarchical` or `global` |
| `--control-label` | global | the same for the control bus |
| `--vcc` | 3.3 | V |
| `--vcc-tol` | 3 | % by which the supply can be off |
| `--vcc-net` | `+3V3` | supply in front of the inductors |
| `--l-tx` | IHLP1210BZEZ4R7M5Z (4.7 uH) | MPN, inductor of VccT |
| `--l-rx` | IHLP1210BZEZ4R7M5Z (4.7 uH) | MPN, inductor of VccR |
| `--host-caps` | GRM21BR61A226ME44L (22 uF), GRM155R71C104KA88D (100 nF) | MPNs, in front of the inductors, per port |
| `--tx-caps` | the same | MPNs, VccT |
| `--rx-caps` | the same | MPNs, VccR |
| `--pull-net` | the net of `--vcc-net` | supply of the pull-ups. It has to be 3.3 V |
| `--r-tx-fault` | 4.7k | MPN or value, 4.7k to 10k. `none` leaves the pull-up out |
| `--r-rx-los` | 4.7k | the same |
| `--r-mod-abs` | 4.7k | the same |
| `--r-scl` | 4.7k | the same |
| `--r-sda` | 4.7k | the same |
| `--r-tx-disable` | none | the same. The module has its own pull-up |
| `--r-rs0` | none | the same. The module has its own pull-down |
| `--r-rs1` | none | the same |
| `--r-case` | 0402 | size of resistors given by value |
| `--chassis-net` | `GND` | net of the cage. Another name gets a power symbol of its own, and you connect it to GND somewhere |
| `--netclass` | SFP | net class of the data pairs |
| `--no-netclasses` | off | leaves out the net class directives. The box stays |
| `--ref-j` | 1 | first connector |
| `--ref-cage` | after the last connector | |
| `--ref-l` | 1 | first inductor, two per port |
| `--ref-r` | 1 | first pull-up |
| `--ref-c` | 1 | first capacitor |
| `--ref-pwr` | 1 | first `#PWR` symbol |
| `--strict` | off | warnings become errors |

Files (command line only; in Python use `write()`, `clipboard()` and `summary()`):

| Option | Default | Notes |
|---|---|---|
| `-o`, `--output` | `sfp_ports.kicad_sch` | schematic to write |
| `--paste` | none | also write a fragment to paste into an open schematic |
| `--gigalib` | `$GIGALIB_DIR` | gigalib clone |

## Nets

| Net | Kind | Direction | Notes |
|---|---|---|---|
| `SFP1{SFP_DATA}` | bus label, `--data-label` | TD in, RD out | one per port: `TD_P`, `TD_N`, `RD_P` and `RD_N`. Net class `SFP`, pairs of 100 ohm |
| `SFP1{SFP_CTL}` | bus label, `--control-label` | both | one per port. `TX_FAULT`, `RX_LOS` and `MOD_ABS` out, `SCL`, `TX_DISABLE`, `RS0` and `RS1` in, `SDA` both |
| `+3V3` | power symbol | in | `--vcc-net` and `--pull-net`. 0.48 A per port with modules of 1.5 W |
| `GND` | power symbol | | also the cage, unless `--chassis-net` says otherwise |
| `J1_VCCT`, `J1_VCCR` | local label | inside | behind the inductors |

- **In and out** are seen from the module: TD goes from the host to the module.
- **`SFP_DATA` and `SFP_CTL` are bus aliases.** A fragment from `--paste` doesn't have them, as aliases belong to the project: add them under *Schematic Setup, Bus Alias Definitions* with the names of the summary. Two SFP blocks with different `--data` or `--control` need aliases of their own.
- **Each port needs its own I2C bus** or a multiplexer. All modules answer to the same address.

## Checks

- **Errors:** part number not in gigalib, cage for another number of ports, SFP part for SFP+, less than 3.14 V at the module (supply tolerance, and the inductor's resistance at 0.5 A), more than 3.46 V, inductor with Isat under 0.6 A or Iheat under 0.5 A, no 100 nF ceramic in a bank, capacitor rated below the supply, pull-up outside of 4.7k to 10k, names that are missing, equal or not allowed, a pin tied to GND that must not be.
- **Warnings:** a signal that needs a pull-up has none here, `TX_DISABLE` left open (the transmitter stays off), a filter that starts at more than twice the frequency of the recommended one, less than 22 uF in front of the inductors.

With the default inductor and a 3 % supply, 3.147 V are left. For a supply of 4 % take one with less resistance, such as IHLP2020CZEK3R3M11 (3.3 uH, 40 mOhm) for both.

## Not checked

- **Inrush current** when a module is plugged in, and the damping of the filter.
- **The rate.** The pairs need 100 ohm. The module has the AC coupling capacitors for both directions, so there are none here.
- **`RS1` with old modules:** contact 9 is VeeR in modules made to INF-8074i, so they short it to GND. Don't drive it high without a resistor.
- **Modules above 1.5 W.**

## Sources

- **SFF-8431 Rev. 4.1:** 3.14 to 3.46 V, 500 mA and 600 mA through each inductor (power level II), 1.5 W, host pull-ups of 4.7k to 10k, pull-up of TX_DISABLE and pull-downs of RS0 and RS1 inside the module. One extract has 4.7k to 7.2k for RX_LOS; the default meets both.
- **Broadcom AFBR-703SDZ, Figure 3:** recommended filter with 4.7 uH, 22 uF and 0.1 uF.
- **Amphenol datasheets HSIOSFP0118EA4 and HSIOEXPRESSPORTSFP0118EA4:** 6 and 16 Gb/s, 0.5 A per contact.
- **gigalib:** all parts. The footprints follow Amphenol's drawings, see [its README](https://github.com/zbigos/kicad-gigalib/tree/master/parts/connectors/amphenol).

SFF-8431 and the Broadcom datasheet were read as web search extracts on 2026-12-24, not as complete documents, because their sites could not be reached. Compare the numbers and Figure 3 with the documents before you rely on them. That the AC coupling is in the module, and INF-8074i's contact 9, are general knowledge and not from an extract.
