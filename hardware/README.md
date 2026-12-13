# Hardware – MoreSense Perilex SmartSwitch

## 3D-printed enclosure

| File | Part | Quantity | Size (mm) |
|---|---|---|---|
| [`enclosure/smartswitch_box.stl`](enclosure/smartswitch_box.stl) | Box with the four mounting tabs | 1 | 164 × 170 × 57 |
| [`enclosure/smartswitch_deksel.stl`](enclosure/smartswitch_deksel.stl) | Lid (front panel) with the cut-out for the Perilex socket | 1 | 137 × 167 × 47 |
| [`enclosure/button_test_reset.stl`](enclosure/button_test_reset.stl) | Push rod for the **Test** and **Reset** buttons | 2 | 5 × 5 × 48 |
| [`enclosure/smartswitch_deksel_tweekleurig.3mf`](enclosure/smartswitch_deksel_tweekleurig.3mf) | Lid as a Bambu Studio project with the text in a second colour | – | – |

The STL files are in millimetres and placed on the print bed (0, 0, 0). The single-colour STL of the lid
contains the text as part of the model; use the 3MF if you want the text in a different colour.

[`enclosure/3mf2stl.py`](enclosure/3mf2stl.py) converts a 3MF export from Fusion 360 or Bambu Studio to STL
(`python 3mf2stl.py input.3mf output.stl`, needs `numpy`).

## MoreSense Remote

| File | Part | Size (mm) |
|---|---|---|
| [`remote/remote_achterkant.stl`](remote/remote_achterkant.stl) | Back cover; the file also contains three fan symbols and a small part as separate pieces | 167 × 80 × 7 (whole plate) |
| [`remote/remote_binnen.stl`](remote/remote_binnen.stl) | Inner part | 76 × 76 × 20 |

The original 3MF files ([`remote_achterkant.3mf`](remote/remote_achterkant.3mf),
[`remote_binnen.3mf`](remote/remote_binnen.3mf)) are included as well.

## Parts list (SmartSwitch)

| Part | Quantity |
|---|---|
| **ESP32 relay board**: ESP32-WROOM-32 with 4 relays (SRD-05VDC-SL-C, 10 A 250 V AC), on-board 230 V AC power supply (terminals N / L), see photo 1 | 1 |
| **AC voltage detection module, 3 channels**: optocoupler inputs for 220 V AC, one per phase L1, L2, L3, see photo 2 | 1 |
| **Perilex socket** (5-pin, 16 A) – mounted in the lid as the output | 1 |
| **Perilex plug** (5-pin, 16 A) with a cable, to the wall socket | 1 |
| Panel fuse holder with fuse F4AL250V (4 A) | 1 |
| Rocker switch I / 0 / II (phase selector) | 1 |
| Cable gland | 1 |
| Screws for the lid; 4 screws and plugs for wall mounting | |

<p align="center">
  <img src="images/esp32_relay_board.png" width="300" alt="Photo 1: ESP32 relay board with 4 relays and 230 V power supply">
  <img src="images/ac_detection_module.png" width="330" alt="Photo 2: 3-channel AC voltage detection module">
</p>
<p align="center"><em>Photo 1: ESP32 relay board &nbsp;·&nbsp; Photo 2: 3-channel AC detection module</em></p>

> ⚠️ This device switches **230 V AC**. Only build it if you are qualified to work with mains voltage.
> See the [Safety](../README.md#safety) section.

## License

The hardware design files are licensed under [CERN-OHL-S v2](LICENSE).
