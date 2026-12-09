#!/bin/bash
# Builds everything and puts the final installers + guide in "Offload Verify - Release/"
set -e
cd "$(dirname "$0")"
./build_mac_portable.sh
./build_windows_portable.sh
R="Offload Verify - Release"; rm -rf "$R"; mkdir -p "$R/Mac" "$R/Windows"
STAGE=".build-cache/dmg"; rm -rf "$STAGE"; mkdir -p "$STAGE"
ditto "dist/Offload Verify.app" "$STAGE/Offload Verify.app"; ln -s /Applications "$STAGE/Applications"
hdiutil create -quiet -volname "Offload Verify" -srcfolder "$STAGE" -ov -format UDZO "$R/Mac/Offload Verify.dmg"
cp "dist/Offload Verify - Windows.zip" "$R/Windows/"
sips -Z 160 assets/icon.png --out .build-cache/icon160.png >/dev/null
B64=$(base64 -i .build-cache/icon160.png | tr -d '\n')
sed "s|__ICON__|$B64|" docs/guide_template.html > "$R/طريقة التثبيت والاستخدام.html"
echo "Release ready: $R"
