#!/bin/bash
# Builds "dist/Offload Verify.app" with Python bundled inside, for BOTH Apple Silicon and Intel Macs.
# Needs nothing installed (no Xcode, no Python): downloads portable Python once into .build-cache/.
set -e
cd "$(dirname "$0")"
PYVER="3.12.15"; REL="20261021"; PYMINOR="3.12"
CACHE=".build-cache"; mkdir -p "$CACHE"
[ "$(uname -m)" = arm64 ] && HOST=aarch64 || HOST=x86_64

APP="dist/Offload Verify.app"; C="$APP/Contents"
rm -rf "$APP"; mkdir -p "$C/MacOS" "$C/Resources/app/assets"

for ARCH in aarch64 x86_64; do
  TGZ="$CACHE/python-$ARCH.tar.gz"
  if [ ! -f "$TGZ" ]; then
    curl -L --fail -o "$TGZ" "https://github.com/astral-sh/python-build-standalone/releases/download/$REL/cpython-$PYVER%2B$REL-$ARCH-apple-darwin-install_only_stripped.tar.gz"
  fi
  mkdir -p "$C/Resources/py-$ARCH"
  tar xzf "$TGZ" -C "$C/Resources/py-$ARCH" --strip-components 1
  cp "$C/Resources/py-$ARCH/bin/python$PYMINOR" "$C/MacOS/engine-$ARCH"
done

# xxhash (fast checksums) for each architecture, installed with the host's Python
HOSTPY="$C/Resources/py-$HOST/bin/python3"
for ARCH in aarch64 x86_64; do
  [ $ARCH = aarch64 ] && PLAT=macosx_11_0_arm64 || PLAT=macosx_10_9_x86_64
  "$HOSTPY" -m pip install -q --disable-pip-version-check --only-binary=:all: \
      --platform "$PLAT" --python-version "$PYMINOR" --implementation cp \
      --target "$C/Resources/py-$ARCH/lib/python$PYMINOR/site-packages" xxhash certifi customtkinter \
    || echo "xxhash skipped for $ARCH (BLAKE2b will be used)"
done

cp offload_verify.py account.py "$C/Resources/app/"
cp assets/icon.png assets/icon_64.png assets/icon_128.png "$C/Resources/app/assets/"
cp assets/icon.icns "$C/Resources/AppIcon.icns"

cat > "$C/MacOS/Offload Verify" <<'SH'
#!/bin/bash
DIR="$(cd "$(dirname "$0")" && pwd)"
[ "$(uname -m)" = arm64 ] && ARCH=aarch64 || ARCH=x86_64
unset PYTHONPATH PYTHONSTARTUP
export PYTHONHOME="$DIR/../Resources/py-$ARCH"
exec "$DIR/engine-$ARCH" -s -P "$DIR/../Resources/app/offload_verify.py"
SH
chmod +x "$C/MacOS/Offload Verify"

cat > "$C/Info.plist" <<'PL'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Offload Verify</string>
  <key>CFBundleDisplayName</key><string>Offload Verify</string>
  <key>CFBundleExecutable</key><string>Offload Verify</string>
  <key>CFBundleIdentifier</key><string>com.abharfilms.offloadverify</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>__VERSION__</string>
  <key>CFBundleVersion</key><string>__VERSION__</string>
  <key>NSHumanReadableCopyright</key><string>© abharfilms — https://abharfilms.com</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>LSApplicationCategoryType</key><string>public.app-category.video</string>
  <key>LSMinimumSystemVersion</key><string>11.0</string>
</dict></plist>
PL

# ad-hoc signature so macOS doesn't call the app "damaged" on other Macs
VERSION=$(grep "^APP_VERSION" offload_verify.py | cut -d'"' -f2)
sed -i "" "s|__VERSION__|$VERSION|g" "$C/Info.plist"
codesign --force --deep --sign - "$APP" 2>/dev/null || echo "codesign skipped"
touch "$APP"
echo "Built: $APP"
