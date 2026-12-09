"""
Offload Verify - update checks (GitHub Releases).
"""

import json
import os
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request

GITHUB_REPO = "Sceneci/offload-verify"   # GitHub "owner/repository" where new versions are published


def config_dir():
    if sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    elif sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    d = os.path.join(base, "Offload Verify")
    os.makedirs(d, exist_ok=True)
    return d


def _ssl_context():
    try:
        import certifi  # bundled with the app builds
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:  # noqa
        return ssl.create_default_context()


def _http_json(url, form=None, timeout=15, user_agent="OffloadVerify"):
    data = urllib.parse.urlencode(form).encode() if form is not None else None
    req = urllib.request.Request(url, data=data, headers={"User-Agent": user_agent, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode("utf-8"))
        except Exception:  # noqa
            raise OSError(f"Server error {e.code}") from e


# ------------------------------------------------------------------ updates
def _vtuple(v):
    out = []
    for part in v.strip().lstrip("vV").split("."):
        num = "".join(ch for ch in part if ch.isdigit())
        out.append(int(num) if num else 0)
    return tuple(out + [0] * (3 - len(out)))


def check_for_update(current_version):
    """Returns None, or {"version", "notes", "url", "page"} when GitHub has a newer release."""
    if not GITHUB_REPO.strip():
        return None
    r = _http_json(f"https://api.github.com/repos/{GITHUB_REPO.strip()}/releases/latest",
                   user_agent=f"OffloadVerify/{current_version}")
    tag = r.get("tag_name") or ""
    if not tag or _vtuple(tag) <= _vtuple(current_version):
        return None
    want = ".dmg" if sys.platform == "darwin" else ".zip" if sys.platform == "win32" else None
    url = r.get("html_url")
    for a in r.get("assets") or []:
        name = (a.get("name") or "").lower()
        if want and name.endswith(want):
            url = a.get("browser_download_url") or url
            break
    return {"version": tag.lstrip("vV"), "notes": (r.get("body") or "").strip(), "url": url,
            "page": r.get("html_url")}
