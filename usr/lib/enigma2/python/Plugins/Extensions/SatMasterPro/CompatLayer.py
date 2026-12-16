# -*- coding: utf-8 -*-
"""
CompatLayer.py
Provides unified abstractions across Python 2.7 and Python 3.x and
all major Enigma2 distributions (Egami, OpenATV, OpenPLi, VTi, BlackHole, DreamOS, Pure2).
"""
from __future__ import print_function, unicode_literals
import os
import sys

PY3 = sys.version_info[0] >= 3

if PY3:
    from urllib.request import urlopen, Request
    from urllib.error import URLError, HTTPError
    string_types = (str,)
else:
    from urllib2 import urlopen, Request, URLError, HTTPError
    string_types = (basestring,)  # noqa: F821


def e2str(val):
    """Converts text safely to Enigma2 SWIG-compatible str in both Python 2.7 and Python 3."""
    if val is None:
        return "" if PY3 else b""
    if PY3:
        return str(val)
    if isinstance(val, unicode):  # noqa: F821
        return val.encode("utf-8", "replace")
    return str(val)


def detect_enigma2_image():
    """Detects the installed Enigma2 distribution for skin/API adaptation."""
    version_files = [
        ("/etc/image-version", "image"),
        ("/etc/issue", "issue"),
        ("/etc/opkg/arch.conf", "arch"),
    ]
    raw_info = ""
    for fpath, _ in version_files:
        if os.path.exists(fpath):
            try:
                with open(fpath, "r") as f:
                    raw_info += f.read().lower() + "\n"
            except Exception:
                pass

    for dist in ("egami", "openatv", "openpli", "vti", "blackhole", "pure2", "newnigma2", "dreamos"):
        if dist in raw_info:
            return dist
    return "enigma2-generic"


def connect_timer(timer_obj, callback_fn):
    """Binds an eTimer callback safely on both DreamOS and OE-Alliance/OpenPLi."""
    try:
        timer_obj.callback.append(callback_fn)
    except AttributeError:
        timer_obj.timeout.connect(callback_fn)


def get_screen_resolution():
    """Returns active desktop resolution tuple (width, height) with safe fallback."""
    try:
        from enigma import getDesktop
        desktop = getDesktop(0)
        return desktop.size().width(), desktop.size().height()
    except Exception:
        return 1920, 1080


def get_default_backup_dir():
    """Prefers /media/hdd/SatMasterBackups if HDD is mounted, otherwise /etc/enigma2/satmaster_backups."""
    if os.path.isdir("/media/hdd"):
        return "/media/hdd/SatMasterBackups"
    return "/etc/enigma2/satmaster_backups"


def http_get_text(url, timeout=12):
    """Performs HTTP/HTTPS GET with gzip decompression and SSL fallback for older Enigma2 OpenSSL."""
    import gzip
    import io
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; SatMasterPro-Enigma2/3.5.1)",
        "Accept-Encoding": "gzip, deflate",
    }
    req = Request(url, headers=headers)
    try:
        resp = urlopen(req, timeout=timeout)
    except Exception as err:
        err_msg = str(err).lower()
        if "ssl" in err_msg or "certificate" in err_msg or "verify" in err_msg:
            import ssl
            ctx = ssl._create_unverified_context()
            resp = urlopen(req, timeout=timeout, context=ctx)
        else:
            raise
    raw = resp.read()
    enc = ""
    try:
        enc = str(resp.headers.get("Content-Encoding", "")).lower()
    except Exception:
        enc = ""
    if ("gzip" in enc or (isinstance(raw, bytes) and raw[:2] == b"\x1f\x8b")) and raw:
        try:
            raw = gzip.GzipFile(fileobj=io.BytesIO(raw)).read()
        except Exception:
            pass
    if isinstance(raw, bytes):
        return raw.decode("utf-8", errors="replace")
    return raw


def http_get_json(url, timeout=10):
    """Performs a lightweight HTTP GET and returns decoded JSON dict."""
    import json
    return json.loads(http_get_text(url, timeout=timeout))
