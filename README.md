# Offload Verify

**Make sure every file really made it from the card to your backups before you format.**

Offload Verify is a free, open-source offload checker for DITs, camera assistants and editors. Pick the source (a camera card, a drive, any folder) and one or more backups, and it tells you, file by file, whether each copy is complete. It works on macOS and Windows.

Made by [abharfilms](https://abharfilms.com) · part of [Sceneci](https://github.com/Sceneci)'s open-source tools for filmmakers.

## What it does

- Compares the source with every backup in one of two modes:
  - **Full checksum (xxHash64)**: reads every file completely and compares fingerprints. Use this before formatting.
  - **Quick**: names and sizes only, for a fast first look.
- Flags each problem clearly:
  - `MISSING`: the file isn't in the backup.
  - `SIZE MISMATCH`: the file is there but its size is wrong (an interrupted copy).
  - `CHECKSUM MISMATCH`: the size is right but the content is corrupted.
- Shows a big **green** bar when it's safe to format and a **red** one when it isn't.
- **Copy selected** re-copies only the missing or damaged files and verifies them with a checksum after copying.
- **Export report** writes a CSV with every file and its checksum.
- Ignores system files such as `.DS_Store`, `._*` and `System Volume Information`.

> Choose the backup folder that holds the copied files. If you pick its parent (for example `Backup`, with `A001` inside), Offload Verify finds `A001` on its own.

## Download

Get the latest Mac (`.dmg`) and Windows (`.zip`) builds from [Releases](https://github.com/Sceneci/offload-verify/releases). The app checks for new versions on its own.

On first launch, macOS may say the app is from an unidentified developer: right-click the app → **Open**.

## Run from source

Requires Python 3.10+ with Tk.

```bash
pip install -r requirements.txt
python offload_verify.py
```

## Build

- **macOS**: `./build_mac_portable.sh` → `dist/Offload Verify.app` (no Python or Xcode needed on the target Mac).
- **Windows**: on a Windows machine with Python, run `build_windows.bat` → `dist\Offload Verify.exe`.
- **Without a Windows machine**: push to GitHub; the **Build apps** workflow in Actions builds both.
- `./make_release.sh` builds everything and puts the installers and the user guide in `Offload Verify - Release/`.

## Files

| File | What it is |
|---|---|
| `offload_verify.py` | The app (name, author and website are at the top: `APP_NAME`, `AUTHOR`, `WEBSITE`). |
| `account.py` | Update checks against GitHub Releases. |
| `assets/` | Icons (`make_icon.py` redraws them). |
| `OffloadVerify.spec`, `assets/version_info.txt` | Windows build metadata. |
| `docs/guide_template.html` | The Arabic install and usage guide shipped with releases. |

## Contributing

Issues and pull requests are welcome, especially reports from real offloads (camera, card type, file system, OS). Keep one change per pull request and describe how you tested it.

## بالعربي

برنامج مجاني ومفتوح المصدر بيتأكد إن كل ملفات الكارت اتنقلت للباك أب كاملة قبل ما تعمل فورمات. شغال على الماك والويندوز، وبيقارن الملفات بالـ checksum (xxHash64) أو بالأسماء والأحجام بس.

## License

MIT, see [LICENSE](LICENSE).
