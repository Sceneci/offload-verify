# PyInstaller build recipe for Offload Verify by abharfilms (macOS + Windows)
# Build:  pyinstaller --noconfirm OffloadVerify.spec
import sys

NAME = "Offload Verify"
import re
VERSION = re.search(r"^APP_VERSION = \"([^\"]+)\"", open("offload_verify.py", encoding="utf-8").read(), re.M).group(1)

from PyInstaller.utils.hooks import collect_data_files
a = Analysis(["offload_verify.py"], datas=collect_data_files("customtkinter") + [("assets/icon.png", "assets"), ("assets/icon_64.png", "assets"), ("assets/icon_128.png", "assets"), ("assets/icon.ico", "assets")], hiddenimports=["xxhash", "certifi", "account"])
pyz = PYZ(a.pure)

if sys.platform == "darwin":
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=NAME, console=False, icon="assets/icon.icns")
    coll = COLLECT(exe, a.binaries, a.datas, name=NAME)
    app = BUNDLE(
        coll,
        name=f"{NAME}.app",
        icon="assets/icon.icns",
        bundle_identifier="com.abharfilms.offloadverify",
        version=VERSION,
        info_plist={
            "CFBundleDisplayName": NAME,
            "CFBundleShortVersionString": VERSION,
            "NSHumanReadableCopyright": "© abharfilms — https://abharfilms.com",
            "NSHighResolutionCapable": True,
            "LSApplicationCategoryType": "public.app-category.video",
        },
    )
else:
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name=NAME, console=False,
              icon="assets/icon.ico", version="assets/version_info.txt")
