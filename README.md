# MoreSense Perilex SmartSwitch

**Make any mechanical ventilation unit with a Perilex plug smart — without cutting a single wire.**

The SmartSwitch is an ESP32-based adapter that sits between the Perilex wall socket and the plug of your ventilation unit (MVHR / mechanical extract unit, common in the Netherlands and Belgium). Your existing 3-position wall switch keeps working and always has priority, while you gain control via a web interface, a wireless remote, a weekly schedule, Homey, MQTT (e.g. Home Assistant) and an HTTP API.

<p align="center">
  <img src="docs/images/product_overview.png" width="330" alt="SmartSwitch with Perilex cable and plug">
  <img src="docs/images/product_angle.png" width="330" alt="SmartSwitch seen at an angle">
</p>

> ⚠️ **Mains voltage.** This device switches 230 V AC. Building, modifying or opening it is at your own risk. See [Safety](#safety).

<p align="center">
  <img src="docs/images/home.png" width="230" alt="Home screen">
  <img src="docs/images/sched_week.png" width="300" alt="Weekly schedule">
</p>

## Features

### Works with common brands
- **Phase selector switch** on top of the device for the permanent phase: position 1 = **L1** (e.g. Itho Daalderop, Duco), position 2 = **L3** (e.g. Orcon, Zehnder), middle position 0 = completely off. It guarantees the SmartSwitch is always powered and that two phases can never be connected to each other.
- **Automatic L1/L3 detection** on first start (wall switch in position 1). Can be changed in the settings (*Type Box*).
- **Miswired wall switch?** (position 2 = high, position 3 = medium) One checkbox swaps medium and high — no rewiring needed.

<p align="center">
  <img src="docs/images/product_front.png" width="230" alt="Front: input LEDs, output socket and status LEDs">
  <img src="docs/images/product_top.png" width="320" alt="Top: fuse holder, phase selector I/0/II and cable gland">
</p>

### Control
- Speeds **OFF, Low, Medium, High** — the unit can be switched off completely.
- Existing **wall switch stays in charge** (Manual Override: automations are ignored for a configurable time after manual use).
- Mobile-friendly **web interface** (can be added to the phone's home screen).
- Battery-powered **MoreSense Remote** via ESP-NOW with delivery confirmation, up to 20 remotes per switch.
- Push button on the device to cycle through the speeds.

### Weekly schedule
- Up to **8 switching moments per day**, like a programmable thermostat.
- Visual week overview with a coloured bar per day; **copy a day** to other days.
- Manual control (wall switch, remote, web, Homey, MQTT, HTTP) holds **until the next switching moment**.
- Enable/disable via web interface, MQTT or HTTP.

<p align="center"><img src="docs/images/sched_editor.png" width="300" alt="Editing a day"></p>

### Smart home integration
- **Homey Pro** via Homeyduino (dim slider: 0 % = off, 1–33 % low, 34–66 % medium, 67–100 % high).
- **MQTT** with JSON state and commands — works with Home Assistant (auto-discovery) and others. A ready-made REST package for Home Assistant is in [`docs/homeassistant/`](docs/homeassistant/).
- **HTTP API** for setting the speed, reading the status and controlling the schedule.

See **[docs/API.md](docs/API.md)** for all endpoints, topics and payloads.

### Safety features
- **Permanent Phase Guard** – the permanent phase stays energised while changing speed, so the electronics in the unit do not restart.
- **Break-before-make** – the old phase is switched off 20 ms before the new one is switched on; two speeds are never active at once.
- **Cooker-group protection (Emergency Lock)** – if L1, L2 and L3 are live at the same time (plugged into a cooker socket), all outputs are switched off and locked.
- Ventilation runs **immediately after plugging in**, even before WiFi is configured.

### Other
- WiFi setup via captive portal (`Ventilatie_Config_AP`); automatic fallback to the previous network if a network change fails.
- Time via **two configurable NTP servers** (a local NTP server works without internet), time zones for all of Europe with automatic DST.
- Firmware update via the web interface (OTA upload of a `.bin` file).
- Extensive **Dutch user manual** (PDF) with screenshots.

## Repository layout

| Folder | Contents | License |
|---|---|---|
| [`firmware/`](firmware/) | Arduino sketch for the SmartSwitch (ESP32) and build instructions | GPL-3.0 |
| [`docs/`](docs/) | [API documentation](docs/API.md), [Dutch user manual (PDF)](docs/MoreSense_SmartSwitch_Gebruiksaanwijzing_v1.1.83.pdf), [Home Assistant package](docs/homeassistant/) and the [scripts that generate the manual](docs/manual/) | GPL-3.0 |
| [`hardware/`](hardware/) | 3D-print files (STL) for the enclosure and the MoreSense Remote, and the parts list | CERN-OHL-S-2.0 |

## Getting started

1. Print the enclosure and get the parts (see [`hardware/`](hardware/)), or use an existing SmartSwitch.
2. Flash the firmware (see [`firmware/README.md`](firmware/README.md)).
3. Set the **phase selector** on top of the device to match your ventilation unit (position 1 = L1, position 2 = L3).
4. Put the wall switch in position 1, plug the ventilation unit into the SmartSwitch and the SmartSwitch into the Perilex socket.
5. Connect to the WiFi network **`Ventilatie_Config_AP`** and enter your own WiFi credentials.
6. Open **http://ventilatiebox.local** (or the IP address of the device).

The complete step-by-step guide is in the [user manual (Dutch, PDF)](docs/MoreSense_SmartSwitch_Gebruiksaanwijzing_v1.1.83.pdf).

## Perilex wiring in short

| Speed | Unit with L1 permanent (Itho, Duco) | Unit with L3 permanent (Orcon, Zehnder) |
|---|---|---|
| Low | L1 | L3 |
| Medium | L1 + L2 | L3 + L2 |
| High | L1 + L3 | L3 + L1 |

Always check the Perilex connection diagram in the manual of your own ventilation unit.

## Project status

Firmware version **1.1.83** – beta. Tested on the author's own installation. Feedback, issues and pull requests are welcome.

## Safety

- The SmartSwitch switches **230 V AC**. Only build or modify it if you are qualified to work with mains voltage. Never open the enclosure while it is plugged in.
- Never connect it to a cooker group (multi-phase Perilex outlet). The firmware detects this and locks all outputs, but do not rely on that as your only protection.
- This is a hobby / open-source project. It is provided **without any warranty**, and it does not carry a CE marking. If you sell devices based on this design, you are the manufacturer and responsible for compliance (EMC, RED, LVD, RoHS, etc.).

## License

- **Firmware, software and documentation:** [GNU GPL v3.0](LICENSE)
- **Hardware design files** (`hardware/`): [CERN-OHL-S v2](hardware/LICENSE)

Copyright © 2026 Lars Machiels / MoreSense. "MoreSense" is the name of the author's project; please use a different name for derived products.
