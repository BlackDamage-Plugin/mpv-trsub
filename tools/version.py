#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Surum numarasinin TEK kaynagi.

`installer/mpv-trsub.nsi` icindeki VERSION satirini okur ve dosya adlarini
uretir. Boylece surum numarasi tek yerde durur; setup EXE, ZIP ve artifact
adlari hep ayni numarayi tasir.
"""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NSI = os.path.join(ROOT, "installer", "mpv-trsub.nsi")
FALLBACK = "0.0.0"

_VERSION_RE = re.compile(r'^\s*!define\s+VERSION\s+"([0-9]+\.[0-9]+\.[0-9]+)"', re.M)


def version():
    try:
        with open(NSI, encoding="utf-8") as f:
            m = _VERSION_RE.search(f.read())
        if m:
            return m.group(1)
    except OSError:
        pass
    return FALLBACK


def setup_name(ver=None):
    return "mpv-trsub-setup-%s.exe" % (ver or version())


def zip_name(ver=None):
    return "mpv-trsub-%s.zip" % (ver or version())


def live_zip_name():
    """Depoda tutulan (git'te izlenen) paket adi — surum TASIMAZ."""
    return "mpv-trsub.zip"


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "setup":
        print(setup_name())
    elif len(sys.argv) > 1 and sys.argv[1] == "zip":
        print(zip_name())
    else:
        print(version())
