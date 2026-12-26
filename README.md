# Smobot for Home Assistant

Custom [Home Assistant](https://www.home-assistant.io/) integration for the
[SMOBOT](https://smobot.com/) robotic damper controller for kamado grills
(Big Green Egg, Kamado Joe, Primo, …).

Talks **directly to the Smobot on your local network** — no cloud, no
mysmobot.com account, no scraping. It uses the same local HTTP endpoints the
device's built-in web UI uses.

## Entities

| Entity | Description |
|---|---|
| Climate | Thermostat-style card: current pit temperature + target setpoint (100–800 °F, 5° steps). `hvac_action` shows *heating* while the damper is open, *idle* when closed. |
| Pit temperature | Grill temperature sensor |
| Food probe 1 / 2 | Food probe sensors (`unknown` when a probe is unplugged) |
| Setpoint | Target temperature as a sensor (handy for graphs) |
| Damper position | Damper opening, 0–100 % |
| Cook timer | Elapsed cook time (HH:MM:SS), kept by Home Assistant: starts when the pit reaches 130 °F, stops after 30 min without contact. The device's own `time` field never leaves 00:00:00 |
| Reset cook timer (button) | Restart the cook timer from zero |
| Lid | Lid-open detection (binary) |
| Connectivity | Whether the controller is reachable — i.e. powered on (diagnostic, always available) |
| Control error, damper state, SOT, flags | Raw diagnostics, disabled by default |

A grill that is **powered off between cooks is expected**: entities go
unavailable and recover automatically within one poll (15 s) of power-on. Use
the Connectivity sensor to automate on grill power-on/off.

## Installation

### HACS (recommended)

1. HACS → three-dot menu → *Custom repositories* → add this repository URL,
   category **Integration**.
2. Install **Smobot**, restart Home Assistant.
3. *Settings → Devices & Services → Add Integration → Smobot*, enter the
   device's IP address (give it a DHCP reservation in your router).

### Manual

Copy `custom_components/smobot/` into your Home Assistant `config/custom_components/`
directory and restart.

## Local API notes (reverse-engineered)

The Smobot serves a tiny web UI on port 80:

- `GET /ajax/smobot` → status JSON:
  `{"time":"00:00:00","grl":219,"fd1":141,"fd2":999,"err":6,"p":5,"i":25,"d":0,"dpr":30,"ld":0,"set":225,"ds":1,"sot":1,"kp":80,"ki":60,"kd":100,"flg":67}`
  - `grl` pit temp, `fd1`/`fd2` food probes, `set` setpoint (all °F on a
    Fahrenheit-configured device), `dpr` damper position 0–100, `ld` lid detection (0 off, 1 armed, 2 an opening was detected; stays 2 after the lid is shut),
    `time` cook timer, `kp/ki/kd` PID gains, `p/i/d` live PID terms,
    `err` = PID control error (`set − grl`), `ds`/`sot`/`flg` unknown.
  - `999` means "not available" (e.g. unplugged probe).
- `POST /ajax/setgrillset` with form body `setpoint=<int>` → replies `OK`.

Quirks handled by this integration: the embedded HTTP server is slow and
erratic (0.6–17 s per response observed), so the client uses a fresh
connection per request, one request at a time, a 30 s timeout, and one retry.

### Testing without Home Assistant

```bash
pip install aiohttp
python scripts/dev_test.py 192.168.1.50 status
python scripts/dev_test.py 192.168.1.50 set 250
```

## Disclaimer

Not affiliated with IOT Controls, LLC / SMOBOT. Uses undocumented local
endpoints; a firmware update could change them.
