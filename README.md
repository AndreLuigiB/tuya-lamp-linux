# Tuya lamp on Linux — color, schedules, animations and keyboard sync

A Linux desktop app (GTK 4, Python) that controls a **Tuya / Smart Life Wi-Fi bulb over the local network** (no cloud round trip
after setup). Tested with a Tramontina T-Smart bulb; it should work with any Tuya/Smart Life color bulb.

> **Works with the AULA F108 Pro keyboard app.** With [aula-f108-pro-linux](https://github.com/AndreLuigiB/aula-f108-pro-linux)
> open, the **Keyboard** tab makes the bulb follow the keyboard lighting: the effect color, the per-key profile or the current frame
> of a real-time animation (including music and screen mirroring).

The interface is in Brazilian Portuguese for now. Instructions in Portuguese: [below](#português).

| Light | Schedules | Animations | Keyboard sync |
|---|---|---|---|
| ![](docs/img/lampada-luz.png) | ![](docs/img/lampada-horarios.png) | ![](docs/img/lampada-animacoes.png) | ![](docs/img/lampada-teclado.png) |

## Install

```bash
sudo apt install python3-gi gir1.2-gtk-4.0 python3-venv       # Fedora: python3-gobject gtk4 | Arch: python-gobject gtk4
git clone https://github.com/AndreLuigiB/tuya-lamp-linux.git
cd tuya-lamp-linux
./install.sh                                                  # creates .venv with tinytuya and adds the menu entry
```

Before the first use, get the bulb's local key: **[docs/TUYA-LAMP.md](docs/TUYA-LAMP.md)** (step by step), then
`.venv/bin/python configurar_lampada.py`.

## What it does

- **Luz** (Light): on/off, color wheel, white with brightness and warm↔cold temperature, "turn off in N minutes" (the bulb's own
  countdown), saved lights. On start the app reads the bulb's real state.
- **Horários** (Schedules): daily times with an action (color, white, off). They run while the app is open (it can be minimized).
- **Animações**: ready-made (breathing, rainbow, two colors, candle, pulse, random colors) and your own **sequences of steps**
  (color + duration + "smooth into the next"), saved in `~/.config/luzes/animacoes-lampada/`.
- **Teclado** (Keyboard sync): follows the [AULA F108 Pro app](https://github.com/AndreLuigiB/aula-f108-pro-linux), which publishes its
  current color in `$XDG_RUNTIME_DIR/luzes-teclado.json`. Follow the dominant or the average color, with optional "vivid color" and
  "turn off with the keyboard".

Measured on the tested bulb: it accepts about 4–5 changes per second, so the app sends at most one change every 0.24 s (latest value
wins); keyboard sync lags about 0.4 s. Protocol notes: [docs/PROTOCOL.md](docs/PROTOCOL.md).

Command line: `.venv/bin/python lampada.py "Arco-íris" 10` runs a lamp animation for 10 s.

Settings: `~/.config/luzes/config.json` (bulb id, IP and **local key**, permission 600), `~/.config/luzes/tuya_nuvem.json` (Tuya
cloud keys used only by `configurar_lampada.py`, permission 600), `~/.config/luzes/lampada_app.json` (app options).

Uninstall: `./uninstall.sh` (settings are kept).

---

## Português

Aplicativo para Linux que controla uma **lâmpada Wi-Fi Tuya / Smart Life pela rede local**: cor, branco com temperatura, brilho,
desligar em N minutos, horários, animações prontas e feitas por você.

> **Compatível com o aplicativo do teclado AULA F108 Pro.** Com o
> [aula-f108-pro-linux](https://github.com/AndreLuigiB/aula-f108-pro-linux) aberto, a aba **Teclado** faz a lâmpada acompanhar a luz
> do teclado: a cor do efeito, o perfil por tecla ou o quadro atual de uma animação em tempo real (inclusive música e espelho da tela).

Instalação: os comandos acima (`./install.sh`). Antes do primeiro uso, obtenha a chave local da lâmpada seguindo o
[passo a passo](docs/TUYA-LAMP.md#português) e rode `.venv/bin/python configurar_lampada.py`.

Os horários só funcionam com o aplicativo aberto (pode ficar minimizado). Desinstalar: `./uninstall.sh` (as configurações ficam).

Sem ligação com a Tuya ou a Tramontina. Use por sua conta e risco. Protocolo local pela biblioteca
[tinytuya](https://github.com/jasonacox/tinytuya). Licença: [MIT](LICENSE).
