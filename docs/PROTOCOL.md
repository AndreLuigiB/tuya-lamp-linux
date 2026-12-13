# Protocols

Everything here was obtained from USB captures of the vendors' Windows software and verified on real hardware
(AULA F108 Pro wired, Maono PD100X), building on [parsiya/f108-pro](https://github.com/parsiya/f108-pro).
Implementation: `aula_f108.py` and `maono_pd100x.py`.

## Tuya bulb (local)

Through [tinytuya](https://github.com/jasonacox/tinytuya), protocol 3.5. Data points of the tested bulb:

| DP | Meaning |
|---|---|
| 20 | on/off |
| 21 | mode: `white` / `colour` |
| 22 | white brightness 10–1000 |
| 23 | white temperature 0–1000 |
| 24 | color `hhhhssssvvvv` (hex: hue 0–360, saturation 0–1000, value 0–1000) |
| 26 | countdown in seconds (toggles on/off when it ends) |

Measured: ~4–5 changes per second; faster than that the bulb queues them and falls behind.
