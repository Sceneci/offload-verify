#!/bin/bash
# Builds "dist/Offload Verify.app".
# Easiest: uses a bundled portable Python (no Xcode / Python needed).
cd "$(dirname "$0")" && ./build_mac_portable.sh
