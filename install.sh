#!/bin/sh
echo "===================================================="
echo "  SatMaster Pro mizou1984 - Enigma2 Auto Installer  "
echo "===================================================="

REPO="mizouh1984/SatMaster-Pro-mizou1984"
TMP_IPK="/tmp/satmasterpro_latest.ipk"
IPK_URL="https://github.com/${REPO}/releases/latest/download/enigma2-plugin-extensions-satmasterpro_latest_all.ipk"

echo "Downloading latest package from ${REPO}..."
wget --no-check-certificate -qO "$TMP_IPK" "$IPK_URL"

if [ ! -s "$TMP_IPK" ]; then
    echo "Error: Failed to download .ipk from ${IPK_URL}"
    exit 1
fi

echo "Installing SatMaster Pro mizou1984..."
opkg install --force-overwrite "$TMP_IPK"
rm -f "$TMP_IPK"

echo "===================================================="
echo "  Installation Complete! Restarting Enigma2 GUI...  "
echo "===================================================="
sleep 2
killall -9 enigma2 2>/dev/null || init 4 && sleep 2 && init 3
