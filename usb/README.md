# usb

Templates for a USB-C port. They fit together by their default net names.

| Folder | Contents |
|---|---|
| [`bridge/`](bridge/) | USB to FIFO, UART or JTAG |
| [`pd/`](pd/) | power delivery: gets up to 20 V from the adapter |

**There is no template for the receptacle yet.** It needs TVS diodes, and gigalib has none. The receptacle itself is there: `UJ20-C-R-G-TH-P14`, category `usb_connector`.

## A port with 20 V and a FIFO

```sh
python3 pd/TPS25730S/tps25730_gen.py --signals VBUS_GOOD SINK_EN_N CAP_MIS -o pd.kicad_sch
python3 bridge/FT232H/ft232h_gen.py --ref-u 2 --ref-r 9 --ref-c 10 -o fifo.kicad_sch
```

| Net | From | To |
|---|---|---|
| `VBUS` | receptacle | PD controller. **20 V: never connect it to the bridge** |
| `USB_CC1`, `USB_CC2` | receptacle | PD controller |
| `USB_DP`, `USB_DN` | receptacle | bridge |
| `PD{...}` | PD controller | FPGA. `PD.VBUS_GOOD` is 3.4 V while a cable is in, and also goes to the bridge |
| `+20V` | PD controller | the board's regulators, which make the bridge's `+3V3` |

`+20V` has 5 V before the adapter agrees, and keeps a lower voltage with an adapter that has no 20 V. The regulators behind it must stand that.
