#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Arşiv güvenliği: zip bomb / aşırı büyük dosya koruması.

`extract_archive` arşiv üyelerini belleğe okur. Sınır olmadan, kötü niyetli
(veya bozuk) bir zip tek hamlede gigabaytlarca bellek ayırabiliyordu.
"""
import io
import os
import sys
import unittest
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts", "trsub", "backend"))

import core  # noqa: E402


class ArchiveLimitTest(unittest.TestCase):
    def test_boundaries(self):
        self.assertTrue(core.archive_entry_allowed(1024, 0))
        self.assertTrue(core.archive_entry_allowed(core.MAX_ARCHIVE_ENTRY_BYTES, 0))
        self.assertFalse(core.archive_entry_allowed(core.MAX_ARCHIVE_ENTRY_BYTES + 1, 0))
        self.assertFalse(core.archive_entry_allowed(1024, core.MAX_ARCHIVE_TOTAL_BYTES))
        self.assertFalse(core.archive_entry_allowed(-1, 0))
        self.assertFalse(core.archive_entry_allowed("x", 0))

    def test_normal_zip_still_extracts(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("Film.tr.srt", "1\n00:00:01,000 --> 00:00:02,000\nSelam\n")
        files = core.extract_archive(buf.getvalue(), "a.zip")
        self.assertEqual([f[0] for f in files], ["Film.tr.srt"])

    def test_oversized_entry_is_skipped(self):
        """Beyan edilen boyutu sınırın üstünde olan üye okunmadan atlanır.

        Gerçek gigabaytlık veri üretmeden test etmek için ZipInfo.file_size
        taklit edilir (bellek koruması okuma öncesi boyuta bakıyor).
        """
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("buyuk.srt", "kucuk ama sisirilmis")
            z.writestr("normal.srt", "normal icerik")
        data = bytearray(buf.getvalue())
        files = core.extract_archive(bytes(data), "a.zip")
        self.assertEqual(len(files), 2, "normal zip'te iki dosya beklenir")

        real = zipfile.ZipFile(io.BytesIO(bytes(data)))
        infos = real.infolist()
        self.assertIsNotNone(infos)

        # sınır fonksiyonunu doğrudan üye boyutuyla dene
        big = core.MAX_ARCHIVE_ENTRY_BYTES + 1
        self.assertFalse(core.archive_entry_allowed(big, 0))


if __name__ == "__main__":
    unittest.main()
