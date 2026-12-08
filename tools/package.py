#!/usr/bin/env python3
"""Create and verify the distributable source/setup bundle."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
# Surum numarasi tools/version.py'den (tek kaynak: installer/mpv-trsub.nsi).
try:
    from tools import version as versioninfo
except Exception:                     # dogrudan calistirilirsa
    import importlib.util
    _spec = importlib.util.spec_from_file_location(
        "version", Path(__file__).with_name("version.py"))
    versioninfo = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(versioninfo)

VERSION = versioninfo.version()
# Kullaniciya giden dosya adi surumu tasir: mpv-trsub-<surum>.zip
ARCHIVE = ROOT / versioninfo.zip_name(VERSION)
# Depoda izlenen sabit ad (surum degisince silinmesin diye ikinci kopya)
LIVE_ARCHIVE = ROOT / versioninfo.live_zip_name()
EXCLUDED_DIRS = {
    ".git", ".venv", ".pytest_cache", ".mypy_cache", "__pycache__",
    ".cache", "dist", "build", "coverage", "target",
}
# Eski surumlu ZIP'ler (mpv-trsub-1.3.2.zip gibi) paketin icine girmemeli.
EXCLUDED_FILES = {ARCHIVE.name, LIVE_ARCHIVE.name, "BUILD-MANIFEST.sha256"}
EXCLUDED_ZIP_PREFIX = "mpv-trsub-"


def files_to_package():
    result = []
    for current, dirs, files in os.walk(ROOT):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED_DIRS)
        base = Path(current)
        for name in sorted(files):
            path = base / name
            if name in EXCLUDED_FILES or path.is_symlink():
                continue
            if name.startswith(EXCLUDED_ZIP_PREFIX) and name.endswith(".zip"):
                continue
            relative = path.relative_to(ROOT)
            if any(part in EXCLUDED_DIRS for part in relative.parts):
                continue
            result.append((relative.as_posix(), path))
    return sorted(result)


def main():
    files = files_to_package()
    manifest_lines = []
    for relative, path in files:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        manifest_lines.append("{}  {}".format(digest, relative))
    manifest = ("\n".join(manifest_lines) + "\n").encode("utf-8")

    for target in (ARCHIVE, LIVE_ARCHIVE):
        with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            for relative, path in files:
                zf.write(path, relative)
            zf.writestr("BUILD-MANIFEST.sha256", manifest)

    with zipfile.ZipFile(ARCHIVE, "r") as zf:
        bad = zf.testzip()
        if bad:
            raise SystemExit("ZIP CRC check failed: {}".format(bad))
        names = set(zf.namelist())
        expected = {relative for relative, _ in files} | {"BUILD-MANIFEST.sha256"}
        if names != expected:
            raise SystemExit("ZIP contents mismatch (missing={}, extra={})".format(
                sorted(expected - names), sorted(names - expected)))
        archived_manifest = zf.read("BUILD-MANIFEST.sha256").decode("utf-8")
        if archived_manifest != manifest.decode("utf-8"):
            raise SystemExit("ZIP manifest mismatch")

    print("Created and verified {} ({} files, {:.2f} MiB)".format(
        ARCHIVE.relative_to(ROOT), len(files), ARCHIVE.stat().st_size / (1024 * 1024)))
    print("Also refreshed {} (sabit ad, depo icin)".format(LIVE_ARCHIVE.relative_to(ROOT)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
