#!/bin/sh
set -e
VERSION="${1:-3.5.0}"
PKG_NAME="enigma2-plugin-extensions-satmasterpro_${VERSION}_all.ipk"
WORK_DIR="$(mktemp -d)"

mkdir -p "$WORK_DIR/data" "$WORK_DIR/control"
cp -r usr "$WORK_DIR/data/"
find "$WORK_DIR/data" -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
find "$WORK_DIR/data" -type f \( -name "*.pyc" -o -name "*.pyo" \) -delete 2>/dev/null || true

cp CONTROL/* "$WORK_DIR/control/"
for cf in "$WORK_DIR/control/"*; do
    [ -f "$cf" ] && tr -d '\r' < "$cf" > "${cf}.tmp" && mv "${cf}.tmp" "$cf"
done
sed -i "s/^Version:.*/Version: ${VERSION}/" "$WORK_DIR/control/control"
chmod 755 "$WORK_DIR/control/postinst" "$WORK_DIR/control/prerm"
find "$WORK_DIR/data" -type f -name "*.py" -exec chmod 755 {} + 2>/dev/null || true

printf "2.0\n" > "$WORK_DIR/debian-binary"
(cd "$WORK_DIR/control" && tar --format=ustar --numeric-owner --owner=0 --group=0 -czf "$WORK_DIR/control.tar.gz" .)
(cd "$WORK_DIR/data" && tar --format=ustar --numeric-owner --owner=0 --group=0 -czf "$WORK_DIR/data.tar.gz" .)

python3 - "$WORK_DIR" "$PKG_NAME" <<'PYEOF'
import os, sys, time
work_dir, pkg_name = sys.argv[1], sys.argv[2]
mtime = str(int(time.time())).ljust(12)[:12]
out_path = os.path.join(work_dir, pkg_name)
with open(out_path, "wb") as out:
    out.write(b"!<arch>\n")
    for name in ("debian-binary", "control.tar.gz", "data.tar.gz"):
        with open(os.path.join(work_dir, name), "rb") as mf:
            data = mf.read()
        hdr = (
            name.ljust(16)[:16]
            + mtime
            + "0     "
            + "0     "
            + "100644  "
            + str(len(data)).ljust(10)[:10]
            + "`\n"
        ).encode("ascii")
        out.write(hdr)
        out.write(data)
        if len(data) % 2 == 1:
            out.write(b"\n")
PYEOF

mv "$WORK_DIR/$PKG_NAME" "./$PKG_NAME"
rm -rf "$WORK_DIR"
sha256sum "$PKG_NAME" > "${PKG_NAME}.sha256"
echo "Built $PKG_NAME successfully."
