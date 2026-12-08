#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Kullaniciya giden dosya adlari SURUM NUMARASI tasimali.

Kullanici: "artik setup exe ve zip dosyalarinda da surum numarasi yazacak".
Tek kural: surum numarasi TEK yerde (`installer/mpv-trsub.nsi` -> VERSION)
durur; setup EXE, ZIP, artifact ve release varlik adlari oradan uretilir.
"""
import os
import re
import sys
import unittest


class _noop(object):
    """contextlib.nullcontext yerine (py3.6 uyumu gerekmiyor ama basit tutuyoruz)."""

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import version as versioninfo  # noqa: E402

NSI = os.path.join(ROOT, "installer", "mpv-trsub.nsi")
WORKFLOW = os.path.join(ROOT, ".github", "workflows", "build-installer.yml")
PACKAGE = os.path.join(ROOT, "tools", "package.py")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


class VersionSourceTest(unittest.TestCase):
    def test_version_parses(self):
        ver = versioninfo.version()
        self.assertRegex(ver, r"^\d+\.\d+\.\d+$", "installer/mpv-trsub.nsi icinde gecerli VERSION yok")

    def test_helpers_embed_version(self):
        ver = versioninfo.version()
        self.assertEqual(versioninfo.setup_name(ver), "mpv-trsub-setup-%s.exe" % ver)
        self.assertEqual(versioninfo.zip_name(ver), "mpv-trsub-%s.zip" % ver)

    def test_single_source_of_truth(self):
        """Ayni surum numarasi birden fazla dosyada elle yazilmamali."""
        ver = versioninfo.version()
        nsi = read(NSI)
        self.assertEqual(len(re.findall(r'!define\s+VERSION\s+"%s"' % re.escape(ver), nsi)), 1)

    def test_installer_outfile_is_versioned(self):
        nsi = read(NSI)
        self.assertIn('OutFile "..\\dist\\mpv-trsub-setup-${VERSION}.exe"', nsi,
                      "setup EXE adi surum tasimali: mpv-trsub-setup-<surum>.exe")
        self.assertNotIn('OutFile "..\\dist\\mpv-trsub-setup.exe"', nsi)

    def test_zip_archive_is_versioned(self):
        src = read(PACKAGE)
        self.assertIn("versioninfo.zip_name(VERSION)", src,
                      "package.py surumlu ZIP adi uretmeli")
        self.assertIn("LIVE_ARCHIVE", src, "sabit adli depo kopyasi da korunmali")

    def test_workflow_uses_versioned_names(self):
        wf = read(WORKFLOW)
        for required in ("tools/version.py",
                         "steps.ver.outputs.version",
                         "dist\\mpv-trsub-setup-$env:APP_VERSION.exe",
                         "mpv-trsub-$env:APP_VERSION.zip",
                         "dist/mpv-trsub-setup-${{ steps.ver.outputs.version }}.exe",
                         "mpv-trsub-${{ steps.ver.outputs.version }}.zip"):
            self.assertIn(required, wf, "workflow surumlu ad kullanmiyor: %s" % required)

    def test_workflow_has_no_hardcoded_setup_name(self):
        wf = read(WORKFLOW)
        self.assertNotIn("dist/mpv-trsub-setup.exe", wf)
        self.assertNotIn("dist\\mpv-trsub-setup.exe", wf)

    def test_old_versioned_zips_never_get_packaged(self):
        """Eski mpv-trsub-1.3.2.zip gibi dosyalar paketin icine girmemeli."""
        src = read(PACKAGE)
        self.assertIn("EXCLUDED_ZIP_PREFIX", src)
        import zipfile
        ver = versioninfo.version()
        archive = os.path.join(ROOT, versioninfo.zip_name(ver))
        if not os.path.exists(archive):
            self.skipTest("zip henuz uretilmedi (python tools/package.py)")
        with zipfile.ZipFile(archive) as zf:
            nested = [n for n in zf.namelist() if n.lower().endswith(".zip")]
        self.assertEqual(nested, [], "paket icinde baska bir zip var: %s" % nested)

    def test_workflow_yaml_parses(self):
        """Bozuk YAML = CI hic calismaz (1.3.3'te bir kez oldu: isimde ':' vardi)."""
        try:
            import yaml
        except ImportError:
            self.skipTest("pyyaml yok")
        with _noop():
            data = yaml.safe_load(read(WORKFLOW))
        self.assertIn("jobs", data or {}, "workflow YAML okunamadi")
        self.assertIn("build", data["jobs"])

    def test_step_names_have_no_colon(self):
        """Adim adlarinda ':' YAML'i bozar; parantezli aciklama kullan."""
        wf = read(WORKFLOW)
        for line in wf.splitlines():
            m = re.match(r"\s*- name:\s*(.+)$", line)
            if m:
                self.assertNotIn(":", m.group(1).strip(),
                                 "adim adinda ':' var (YAML bozulur): %s" % m.group(1))

    def test_publish_step_is_idempotent(self):
        """Ayni tag icin tekrar publish etmek CI'yi kirmiyor (release varsa durur)."""
        wf = read(WORKFLOW)
        self.assertIn("replace_existing_release", wf,
                      "release varsa duran kacis yolu (replace_existing_release) yok")
        self.assertIn("gh release view", wf, "publish adimi release var mi diye bakmiyor")
        self.assertIn("already exists", wf, "mevcut release durumu kullaniciya soylenmiyor")

    def test_workflow_version_input_is_optional(self):
        """Surum tek kaynaktan gelir; workflow girdisi bos birakilinca NSI'den okunur."""
        wf = read(WORKFLOW)
        self.assertIn('default: ""', wf,
                      "workflow version girdisi bos varsayilanli degil (ayni numara iki yerde tutuluyor)")
        self.assertIn("Version mismatch", wf,
                      "girdi ile NSI uyusmazsa CI patlamali (yanlis surum yayinlanmasin)")

    def test_no_stale_version_mentions(self):
        """Eski surum numarasi dosya adlarinda/dokumanlarda kalmamali."""
        ver = versioninfo.version()
        for doc in ("README.md", "RELEASE_NOTES.md"):
            text = read(os.path.join(ROOT, doc))
            head = text.split("\n# mpv-trsub v", 2)[0] if doc == "RELEASE_NOTES.md" else text
            others = set(re.findall(r"mpv-trsub-(?:setup-)?(\d+\.\d+\.\d+)\.(?:exe|zip)", head))
            stale = sorted(v for v in others if v != ver)
            self.assertEqual(stale, [], "%s icinde eski surumlu dosya adi var: %s" % (doc, stale))

    def test_artifact_and_zip_names_match_helpers(self):
        ver = versioninfo.version()
        self.assertEqual(versioninfo.setup_name(), "mpv-trsub-setup-%s.exe" % ver)
        self.assertEqual(versioninfo.zip_name(), "mpv-trsub-%s.zip" % ver)


if __name__ == "__main__":
    unittest.main(verbosity=2)
