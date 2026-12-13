# Firmware – MoreSense Perilex SmartSwitch

Arduino sketch for the ESP32 in the SmartSwitch.

| File | Contents |
|---|---|
| [`smartswitch/smartswitch.ino`](smartswitch/smartswitch.ino) | Source code |
| [`smartswitch.bin`](smartswitch.bin) | Ready-built firmware (version 1.1.83) for an OTA update |

## Updating an existing SmartSwitch (OTA)

1. Download [`smartswitch.bin`](smartswitch.bin).
2. Open the web interface (`http://ventilatiebox.local` or the IP address) → **Instellingen**, card **Systeem**.
3. Choose the `.bin` file and tap **Update**. The switch restarts by itself; settings are kept.

From the command line:

```sh
curl -F update=@smartswitch.bin http://<ip-address>/update
```

## Building it yourself

| Setting | Value |
|---|---|
| Board package | **esp32 by Espressif Systems** (tested with 3.3.x) |
| Board | ESP32 Dev Module (`esp32:esp32:esp32`) |
| Partition scheme | Default (the firmware uses about 93 % of the app partition) |

Libraries (Arduino Library Manager unless stated otherwise):

| Library | Tested version |
|---|---|
| ArduinoJson | 6.21.x (version 6 API; version 7 is not tested) |
| PubSubClient | 2.8 |
| WiFiManager (tzapu) | 2.0.16-rc.2 |
| Homeyduino | 1.0.2 (from the Athom Homeyduino repository) |

With the Arduino IDE: open `smartswitch/smartswitch.ino`, pick the board and port, and click **Upload**.
For an OTA file use **Sketch → Export Compiled Binary**.

With `arduino-cli`:

```sh
arduino-cli compile --fqbn esp32:esp32:esp32 --output-dir build firmware/smartswitch
arduino-cli upload  --fqbn esp32:esp32:esp32 -p COM3 firmware/smartswitch   # first time, over USB
```

The firmware version is set with `FIRMWARE_VERSION` at the top of the sketch.

See [`../docs/API.md`](../docs/API.md) for the HTTP API and MQTT topics.
