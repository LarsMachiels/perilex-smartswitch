# SmartSwitch API

All interfaces of firmware **1.1.83**. Replace `<ip>` with the IP address of the SmartSwitch
(or use `ventilatiebox.local`, the default hostname).

Speeds: `0` = OFF, `1` = Low, `2` = Medium, `3` = High.

> **Manual Override.** After the wall switch, the remote or the web interface has been used, commands from
> HTTP, MQTT and Homey are ignored for a configurable time (*Manual Override*). The remaining time is
> reported as `override_remaining` (seconds).
>
> **Emergency lock.** If L1, L2 and L3 are live at the same time (cooker socket), all outputs are switched
> off and every command is refused until the cause is removed.

## HTTP API

No authentication. Use it only on a trusted network.

### `GET /set?speed=<0-3>` – set the speed

| Response | Meaning |
|---|---|
| `200 OK` | Speed set |
| `200 Override active` | Ignored because a Manual Override is running |
| `400 Invalid speed (0-3)` | Missing or invalid `speed` |
| `423 Emergency lock` | Refused: emergency lock active |

Add `&source=web` to behave like the web interface: this ends a running Manual Override and always switches.

```sh
curl "http://<ip>/set?speed=2"
```

### `GET /status_api` – status (JSON)

```json
{"speed":1,"lx_perm":1,"lock":0,"ssid":"MyWiFi","rssi":"84% (-58 dBm)","ip":"192.168.1.50",
 "mac":"AA:BB:CC:DD:EE:FF","last_remote":"","last_change":1234,"override_remaining":0,"mqtt_conn":1,
 "just_paired":0,"schedule":1,"next":"vandaag 17:30 Hoog","time_ok":1,"time":"za 13-12-2026 14:05:00",
 "switch_in":"L1","switch_pos":1,"version":"1.1.83"}
```

| Field | Meaning |
|---|---|
| `speed` | Current speed 0–3 |
| `lx_perm` | Permanent phase of the unit: `1` (L1) or `3` (L3) |
| `lock` | `1` = emergency lock active |
| `ssid`, `rssi`, `ip`, `mac` | Network information |
| `last_remote` | Last action from a MoreSense Remote |
| `last_change` | Seconds since the last change at the wall switch |
| `override_remaining` | Seconds left of the Manual Override (`0` = none) |
| `mqtt_conn` | `1` = connected to the MQTT broker |
| `schedule` | `1` = weekly schedule enabled |
| `next` | Next switching moment (text, empty if the schedule is off) |
| `time_ok`, `time` | Whether the clock is set, and the local time |
| `switch_in`, `switch_pos` | Phases live from the wall switch, and the resulting position |
| `version` | Firmware version |

The exact text formats of `rssi`, `next` and `time` are meant for display and may change.

### `GET /last_change` – seconds since the last wall-switch change (plain text)

### Weekly schedule: `/schedule_api`

`GET /schedule_api` returns the schedule:

```json
{"en":true,"time_ok":true,"ntp":true,"wday":5,"min":845,"time":"za 13-12-2026 14:05:00","next":"vandaag 17:30 Hoog",
 "d":[[[420,2],[540,1],[1050,3],[1320,1]], [...], [...], [...], [...], [...], [...]]}
```

- `en`: schedule enabled.
- `wday`: day of the week (`0` = Monday … `6` = Sunday); `min`: minutes since midnight.
- `d`: 7 days (Monday first), each a list of at most 8 switching moments `[minute, speed]`, where
  `minute` is 0–1439 (minutes since midnight) and `speed` 0–3.

`GET /schedule_api?enable=1` (or `0`, `true`, `false`) switches the schedule on or off and returns the same JSON.

`POST /schedule_api` with a JSON body `{"en":true,"d":[...]}` replaces the whole schedule (`en` is optional).
The answer is `400` if the JSON or the schedule is invalid.

```sh
curl -X POST -H "Content-Type: application/json" \
     -d '{"en":true,"d":[[[420,2],[1320,1]],[],[],[],[],[],[]]}' http://<ip>/schedule_api
```

### `POST /update` – firmware update

Multipart upload of a `.bin` file in the field `update`. Answers `OK` and restarts, or `FAIL`.

```sh
curl -F update=@smartswitch.bin http://<ip>/update
```

## MQTT

Configure the broker in the web interface (**Instellingen → MQTT**). Default topics:

| Topic | Direction | Contents |
|---|---|---|
| `ventilatie/state` | published (retained) | Status JSON, see below |
| `ventilatie/command` | subscribed | Commands, see below |
| `smartswitch/<id>/status` | published (retained) | `online` / `offline` (Last Will) |

The state and command topics can be changed in the settings. `<id>` is the MAC address in lower case
without colons, e.g. `aabbccddeeff`.

### Status

Sent on every change and at least once a minute.

```json
{"speed":2,"lx_perm":1,"lock":false,"last_change":"2026-12-13 14:05:00","override_remaining":0,"schedule":true}
```

### Commands

| Payload | Action |
|---|---|
| `{"speed":2}` | Set speed 0–3 (must be a number) |
| `{"state":"OFF"}` | Off (speed 0) |
| `{"state":"ON"}` | On at the last used speed (only if the unit is off) |
| `{"schedule":true}` / `{"schedule":false}` | Weekly schedule on / off |

Ignored commands (Manual Override, emergency lock) trigger a new status message so that dashboards
jump back to the real speed.

```sh
mosquitto_pub -h <broker> -t ventilatie/command -m '{"speed":3}'
```

### Home Assistant auto-discovery

With **Home Assistant discovery** ticked in the MQTT settings (default on), the SmartSwitch publishes
retained configurations under `homeassistant/<component>/<id>/<object>/config` and appears as one device with:

| Entity | Type |
|---|---|
| Ventilation (speed 1–3, on/off) | `fan` |
| Speed (UIT / Laag / Midden / Hoog) | `select` |
| Weekly schedule | `switch` |
| Emergency lock | `binary_sensor` (diagnostic) |
| Override remaining | `sensor` (seconds) |
| Last change | `sensor` (diagnostic) |

The configurations are sent again when Home Assistant publishes `online` on `homeassistant/status`.
Unticking the option removes the entities.

Without MQTT, use the REST package in [`homeassistant/smartswitch_rest.yaml`](homeassistant/smartswitch_rest.yaml).
The manual (chapters 11 and 12) explains both ways step by step.

## Homey

Via **Homeyduino**: the device offers the `dim` capability. 0 % = OFF, 1–33 % = Low, 34–66 % = Medium,
67–100 % = High.
