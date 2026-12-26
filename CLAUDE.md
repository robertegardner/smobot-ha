# smobot-ha

HACS custom integration for the SMOBOT kamado damper controller, using its
undocumented **local** HTTP API (no cloud). Reverse-engineered July 2026 from
the device's own web UI; API details and payload reference in README.

## Commands

- Tests: `python -m pytest` (needs `pip install pytest-homeassistant-custom-component aiohttp`;
  `pytest.ini` sets `asyncio_mode = auto`)
- Live smoke test, no HA required: `python scripts/dev_test.py <device-ip> status` / `... set 250`
- Import check against installed HA: `python -c "import custom_components.smobot"` with repo root on path

## Release process

HACS installs from GitHub release tags: bump `version` in
`custom_components/smobot/manifest.json`, commit, `gh release create vX.Y.Z`.
HACS on the HA box then offers the update in its UI.

## Hard-won device facts (do not "simplify" these away)

- The setpoint POST (`/ajax/setgrillset`) is **form-encoded**, not JSON —
  JSON silently fails. Response body is plain-text `OK`.
- The embedded server is erratically slow (0.6–17 s observed). The client
  needs `TCPConnector(force_close=True, limit=1)`, a 30 s timeout, a lock,
  and one retry. Do not lower the timeout or enable keep-alive.
- `999` is the N/A sentinel for `grl`/`fd1`/`fd2`/`dpr`/`err`/`p`/`i`/`d`.
- `err` = PID control error (`set − grl`), NOT a fault code.
- `ds`/`sot`/`flg` semantics unknown — exposed as raw diagnostic sensors.
- The device's `time` field is dead: nothing in its web UI, app or local API
  starts it (00:00:00 through a whole cook, 2026-12-26). `sensor.smobot_cook_timer`
  is computed in `cooktimer.py` and persisted in `.storage`; do not wire it
  back to `time`.
- `ld` is NOT "lid open": 0 = lid detection off, 1 = on and armed with the
  lid shut, 2 = an opening was detected. It goes 1 -> 2 at the opening and
  then stays at 2 for hours after the lid is shut (seen 2026-12-26), so it
  cannot say "closed" and cannot announce a second opening. `lid.py` works
  both out from the pit temperature (shut = pit 3 F above its low since the
  opening; opening = pit falls 8 F within 35 s). What resets `ld` to 1 is
  unknown. The `LID` key the device page reads has never been seen set.
- Setpoint bounds 100–800 °F, step 5 (from the device UI's input element).
- A powered-off grill is the normal state: `__init__.py` deliberately uses
  `coordinator.async_refresh()` instead of `async_config_entry_first_refresh()`
  so setup succeeds offline; keep the config flow's `confirm_offline` step.

## Deployment

Installed on the owner's HA OS box via HACS (custom repository
robertegardner/smobot-ha). A "Smoker" Lovelace dashboard (`/smoker-dash`,
storage mode) uses these entities — renaming entity IDs breaks it.
