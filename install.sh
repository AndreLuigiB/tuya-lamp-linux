#!/bin/bash
# Creates .venv with tinytuya and adds "Lâmpada controlador" to the application menu (no root).
set -e
D="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
ID=br.luigi.LampadaControlador
APPS="$HOME/.local/share/applications"; ICONES="$HOME/.local/share/icons/hicolor"
python3 -c 'import gi; gi.require_version("Gtk", "4.0"); from gi.repository import Gtk' 2>/dev/null || {
    echo "Missing GTK 4 + PyGObject: sudo apt install python3-gi gir1.2-gtk-4.0 python3-venv"; exit 1; }
echo "== .venv (tinytuya)"
[ -x "$D/.venv/bin/python" ] || python3 -m venv "$D/.venv"
"$D/.venv/bin/pip" install -q -r "$D/requirements.txt"
echo "== Menu entry"
chmod +x "$D/lampada-controlador"
mkdir -p "$APPS" "$ICONES/256x256/apps"
cp "$D/assets/icons/$ID.png" "$ICONES/256x256/apps/$ID.png"
[ -f "$ICONES/index.theme" ] || cp /usr/share/icons/hicolor/index.theme "$ICONES/" 2>/dev/null || true
cat > "$APPS/$ID.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Lâmpada controlador
Comment=Cor, horários, animações e sincronia com o teclado de uma lâmpada Tuya
Exec=$D/lampada-controlador
Icon=$ID
Terminal=false
Categories=Utility;
StartupWMClass=$ID
DESK
gtk-update-icon-cache -q -t "$ICONES" 2>/dev/null || true
update-desktop-database -q "$APPS" 2>/dev/null || true
echo
echo "Done. Before the first use: .venv/bin/python configurar_lampada.py  (see docs/TUYA-LAMP.md)"
