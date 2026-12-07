#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Windows x64 dahili altyazı eşitleme motorlarını (LAPSE v2.6.0 + alass v2.0.0/FFmpeg)
sabit sürümlü URL ve SHA-256 doğrulamasıyla indirip scripts/trsub/bin/ altına hazırlar.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BIN_DIR = ROOT / "scripts" / "trsub" / "bin"
LICENSES_DIR = ROOT / "licenses"
CACHE_DIR = Path(os.environ.get("TRSUB_SYNC_CACHE", str(ROOT / ".cache" / "sync-engines")))

ARCHIVES = {
    "lapse": {
        "version": "2.6.0",
        "filename": "lapse-windows-x64.zip",
        "url": "https://github.com/Schwponaco-org/lapse/releases/download/v2.6.0/lapse-windows-x64.zip",
        "sha256": "adea947a024cc5d2ef1ea966d852db09ff704ce30dae1e43d991386f2ebdc70e",
    },
    "alass": {
        "version": "2.0.0",
        "filename": "alass-windows64.zip",
        "url": "https://github.com/kaegi/alass/releases/download/v2.0.0/alass-windows64.zip",
        "sha256": "e81a72f97f592910e909a2352d6b8c0de0801c51ac1383bad4ebf3f2ecdd2fd8",
    },
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def download_verified(name: str, spec: dict) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    dst = CACHE_DIR / spec["filename"]
    if dst.is_file() and sha256_file(dst) == spec["sha256"]:
        print(f"[cache ok] {name} {spec['version']} ({dst.name})")
        return dst

    print(f"[download] {name} {spec['version']} -> {spec['url']}")
    req = urllib.request.Request(spec["url"], headers={"User-Agent": "mpv-trsub-builder/1.2"})
    tmp = dst.with_suffix(dst.suffix + ".part")
    with urllib.request.urlopen(req, timeout=180) as r, tmp.open("wb") as out:
        shutil.copyfileobj(r, out, 1024 * 1024)
    got = sha256_file(tmp)
    if got != spec["sha256"]:
        tmp.unlink(missing_ok=True)
        raise SystemExit(f"SHA-256 mismatch for {name}: expected {spec['sha256']}, got {got}")
    tmp.replace(dst)
    print(f"[verified] {name} SHA-256 OK ({got[:16]}...)")
    return dst


def safe_extract_zip(archive: Path, target_dir: Path) -> None:
    if target_dir.exists():
        shutil.rmtree(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    target_resolved = target_dir.resolve()
    with zipfile.ZipFile(archive, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            parts = Path(info.filename).parts
            # Strip single top-level wrapper folder (e.g. lapse-windows-x64/ or alass-windows64/)
            rel_parts = parts[1:] if len(parts) > 1 else parts
            dest = (target_dir.joinpath(*rel_parts)).resolve()
            if target_resolved not in dest.parents:
                raise SystemExit(f"Unsafe zip path detected: {info.filename}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, dest.open("wb") as out:
                shutil.copyfileobj(src, out, 256 * 1024)


def verify_staged_binaries() -> None:
    lapse_exe = BIN_DIR / "lapse" / "lapse.exe"
    alass_exe = BIN_DIR / "alass" / "bin" / "alass-cli.exe"
    ffmpeg_exe = BIN_DIR / "alass" / "ffmpeg" / "bin" / "ffmpeg.exe"
    ffprobe_exe = BIN_DIR / "alass" / "ffmpeg" / "bin" / "ffprobe.exe"
    for p in (lapse_exe, alass_exe, ffmpeg_exe, ffprobe_exe,
              BIN_DIR / "lapse" / "onnxruntime.dll", BIN_DIR / "lapse" / "silero_vad.onnx"):
        if not p.is_file():
            raise SystemExit(f"Missing staged binary/asset: {p}")

    if os.name == "nt":
        r1 = subprocess.run([str(lapse_exe), "--vad"], capture_output=True, text=True, timeout=30)
        if r1.returncode != 0 or "silero" not in (r1.stdout + r1.stderr).lower():
            raise SystemExit(f"LAPSE --vad failed (rc={r1.returncode}): {r1.stdout} {r1.stderr}")
        print(f"[verify ok] lapse --vad -> {r1.stdout.strip()}")

        r2 = subprocess.run([str(alass_exe), "--version"], capture_output=True, text=True, timeout=30)
        if r2.returncode != 0:
            raise SystemExit(f"alass-cli --version failed (rc={r2.returncode}): {r2.stdout} {r2.stderr}")
        print(f"[verify ok] alass-cli --version -> {r2.stdout.strip()}")


def copy_licenses() -> None:
    LICENSES_DIR.mkdir(parents=True, exist_ok=True)
    pairs = [
        (BIN_DIR / "lapse" / "LICENSE", LICENSES_DIR / "lapse-GPL-3.0.txt"),
        (BIN_DIR / "alass" / "bin" / "LICENSE.txt", LICENSES_DIR / "alass-GPL-3.0.txt"),
        (BIN_DIR / "alass" / "ffmpeg" / "LICENSE.txt", LICENSES_DIR / "ffmpeg-GPL-3.0.txt"),
    ]
    for src, dst in pairs:
        if src.is_file():
            shutil.copy2(src, dst)


def main() -> int:
    for name, spec in ARCHIVES.items():
        archive = download_verified(name, spec)
        safe_extract_zip(archive, BIN_DIR / name)
    copy_licenses()
    verify_staged_binaries()
    total = sum(p.stat().st_size for p in BIN_DIR.rglob("*") if p.is_file())
    print(f"[done] Staged sync engines in {BIN_DIR} ({total / (1024 * 1024):.1f} MiB uncompressed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
