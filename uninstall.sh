#!/bin/bash
# Removes the menu entry and icon. Keeps the settings in ~/.config/luzes/.
ID=br.luigi.LampadaControlador
rm -f "$HOME/.local/share/applications/$ID.desktop" "$HOME"/.local/share/icons/hicolor/*/apps/$ID.png
update-desktop-database -q "$HOME/.local/share/applications" 2>/dev/null || true
echo "Menu entry removed."
