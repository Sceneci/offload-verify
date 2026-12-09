#!/bin/bash
# Builds "Offload Verify - Windows.zip" FROM A MAC: Python for Windows is bundled inside,
# plus "Install Offload Verify.bat" which installs it with Desktop/Start-menu shortcuts.
set -e
cd "$(dirname "$0")"
PYVER="3.12.15"; REL="20261021"
CACHE=".build-cache"; mkdir -p "$CACHE"
TGZ="$CACHE/python-win64.tar.gz"
[ -f "$TGZ" ] || curl -L --fail -o "$TGZ" "https://github.com/astral-sh/python-build-standalone/releases/download/$REL/cpython-$PYVER%2B$REL-x86_64-pc-windows-msvc-install_only_stripped.tar.gz"

HOSTPY="dist/Offload Verify.app/Contents/Resources/py-$( [ "$(uname -m)" = arm64 ] && echo aarch64 || echo x86_64 )/bin/python3"
[ -x "$HOSTPY" ] || { echo "Build the Mac app first (./build_mac_portable.sh)"; exit 1; }

OUT="dist/Offload Verify - Windows"; F="$OUT/files"
rm -rf "$OUT"; mkdir -p "$F/app/assets"
tar xzf "$TGZ" -C "$F"; mv "$F/python" "$F/runtime"
rm -rf "$F/runtime/tcl/tk8.6/demos" "$F/runtime/Lib/test" "$F/runtime/Lib/idlelib" "$F/runtime/include" "$F/runtime/libs"
"$HOSTPY" -m pip install -q --disable-pip-version-check --only-binary=:all: --platform win_amd64 \
    --python-version 3.12 --implementation cp --target "$F/runtime/Lib/site-packages" xxhash certifi customtkinter \
  || echo "xxhash skipped (BLAKE2b will be used)"
cp offload_verify.py account.py "$F/app/"
cp assets/icon.png assets/icon_64.png assets/icon_128.png assets/icon.ico "$F/app/assets/"
VERSION=$(grep "^APP_VERSION" offload_verify.py | cut -d'"' -f2)
sed "s|__VERSION__|$VERSION|" windows/install.ps1 > "$F/install.ps1"
cp windows/uninstall.ps1 "$F/"
cp "windows/Install Offload Verify.bat" "$OUT/"
(cd dist && rm -f "Offload Verify - Windows.zip" && zip -qr -X "Offload Verify - Windows.zip" "Offload Verify - Windows")
echo "Built: dist/Offload Verify - Windows.zip"
