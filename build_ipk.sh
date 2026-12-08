#!/bin/sh
set -e
VERSION="${1:-3.1.0}"
PKG_NAME="enigma2-plugin-extensions-satmasterpro_${VERSION}_all.ipk"
WORK_DIR="$(mktemp -d)"

mkdir -p "$WORK_DIR/data" "$WORK_DIR/control"
cp -r usr "$WORK_DIR/data/"
cp CONTROL/* "$WORK_DIR/control/"
sed -i "s/^Version:.*/Version: ${VERSION}/" "$WORK_DIR/control/control"
chmod 755 "$WORK_DIR/control/postinst" "$WORK_DIR/control/prerm"

echo "2.0" > "$WORK_DIR/debian-binary"
(cd "$WORK_DIR/control" && tar --numeric-owner -czf "$WORK_DIR/control.tar.gz" .)
(cd "$WORK_DIR/data" && tar --numeric-owner -czf "$WORK_DIR/data.tar.gz" .)
(cd "$WORK_DIR" && ar -r "$PKG_NAME" debian-binary control.tar.gz data.tar.gz)

mv "$WORK_DIR/$PKG_NAME" "./$PKG_NAME"
rm -rf "$WORK_DIR"
sha256sum "$PKG_NAME" > "${PKG_NAME}.sha256"
echo "Built $PKG_NAME successfully."
