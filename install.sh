#!/bin/sh
# Installiert den K95-Client fuer den aktuellen Benutzer. Nur die udev-Regel braucht sudo.
set -e
cd "$(dirname "$0")"

ziel="$HOME/.local/share/k95-client"
mkdir -p "$ziel" "$HOME/.local/bin" "$HOME/.local/share/applications"
rm -rf "$ziel/k95"           # alte Dateien einer frueheren Version nicht liegen lassen
cp -r k95 "$ziel/"

# Eigene Python-Umgebung, damit es auf jeder Distribution gleich laeuft
if ! python3 -m venv "$ziel/venv"; then
    echo "Es fehlt noch: python3-venv (Debian/Ubuntu: sudo apt install python3-venv)"
    exit 1
fi
"$ziel/venv/bin/python" -m pip install -r requirements.txt

cat > "$HOME/.local/bin/k95-client" <<EOF
#!/bin/sh
PYTHONPATH="$ziel" exec "$ziel/venv/bin/python" -m k95 "\$@"
EOF
chmod +x "$HOME/.local/bin/k95-client"

cat > "$HOME/.local/share/applications/k95-client.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=K95-Client
Comment=Beleuchtung und Display der K95 einstellen
Exec="$HOME/.local/bin/k95-client"
Icon=input-keyboard
Categories=Settings;HardwareSettings;
StartupWMClass=k95-client
EOF

echo "Die udev-Regel erlaubt den Zugriff auf die Tastatur (sudo noetig):"
sudo install -m 644 linux/70-k95.rules /etc/udev/rules.d/70-k95.rules
sudo udevadm control --reload
sudo udevadm trigger --subsystem-match=hidraw

echo "Fertig. Start mit: k95-client"
