#!/bin/sh
set -e
REPO="${1:-satmaster-team/enigma2-satmasterpro}"
SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" 2>/dev/null && pwd || pwd)"
PLUGIN_REL="usr/lib/enigma2/python/Plugins/Extensions/SatMasterPro"
TARGET_DIR="/usr/lib/enigma2/python/Plugins/Extensions/SatMasterPro"
LOCAL_IPK="$(ls "$SCRIPT_DIR"/*.ipk 2>/dev/null | head -n 1 || true)"

echo "==================================================="
echo "  SatMaster Pro mizou1984 - Enigma2 Auto Installer "
echo "==================================================="

# Mode 1: Direct local installation from extracted repository folder (e.g. /hdd/...)
if [ -d "$SCRIPT_DIR/$PLUGIN_REL" ] && [ -f "$SCRIPT_DIR/$PLUGIN_REL/plugin.py" ]; then
    echo "Local plugin source detected in: $SCRIPT_DIR"
    echo "Installing directly into $TARGET_DIR ..."
    mkdir -p "$TARGET_DIR"
    cp -rf "$SCRIPT_DIR/$PLUGIN_REL/"* "$TARGET_DIR/"
    chmod 755 "$TARGET_DIR"/*.py 2>/dev/null || true
    mkdir -p "/etc/enigma2/satmaster_backups"
    if [ -d "/media/hdd" ]; then
        mkdir -p "/media/hdd/SatMasterBackups" 2>/dev/null || true
    fi
    if command -v msgfmt >/dev/null 2>&1; then
        for po in "$TARGET_DIR"/locale/*/LC_MESSAGES/*.po; do
            [ -f "$po" ] && msgfmt "$po" -o "${po%.po}.mo" 2>/dev/null || true
        done
    fi
    echo "SatMaster Pro installed successfully from local files!"
    echo "Restarting Enigma2 GUI..."
    if command -v init >/dev/null 2>&1; then
        init 4 && sleep 2 && init 3
    fi
    exit 0
fi

# Mode 2: Local .ipk package placed alongside install.sh
if [ -n "$LOCAL_IPK" ] && [ -f "$LOCAL_IPK" ]; then
    echo "Local IPK detected: $LOCAL_IPK"
    opkg install --force-overwrite "$LOCAL_IPK"
    echo "Installation complete! Restarting Enigma2..."
    init 4 && sleep 2 && init 3
    exit 0
fi

# Mode 3: Remote OTA installation from GitHub Releases
API_URL="https://api.github.com/repos/$REPO/releases/latest"
TMP_IPK="/tmp/satmasterpro.ipk"
echo "Checking GitHub Releases for $REPO ..."

IPK_URL=""
if command -v curl >/dev/null 2>&1; then
    IPK_URL=$(curl -fsSL "$API_URL" 2>/dev/null | grep "browser_download_url.*\.ipk" | head -n 1 | cut -d '"' -f 4 || true)
elif command -v wget >/dev/null 2>&1; then
    IPK_URL=$(wget -qO- "$API_URL" 2>/dev/null | grep "browser_download_url.*\.ipk" | head -n 1 | cut -d '"' -f 4 || true)
else
    echo "Error: Neither curl nor wget is available."
    exit 1
fi

if [ -z "$IPK_URL" ]; then
    echo "Error: No .ipk release found at $API_URL"
    exit 1
fi

echo "Downloading: $IPK_URL"
if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$IPK_URL" -o "$TMP_IPK"
else
    wget -q "$IPK_URL" -O "$TMP_IPK"
fi

echo "Installing IPK package..."
opkg install --force-overwrite "$TMP_IPK"
rm -f "$TMP_IPK"

echo "Installation complete! Restarting Enigma2..."
init 4 && sleep 2 && init 3
