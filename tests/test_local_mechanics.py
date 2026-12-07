#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Yerel mekanik testleri: altyazı kaydırma, yedekten geri alma, gömülü çıkarma.

Ağ gerekmez; hepsi geçici klasörde gerçek dosyalarla çalışır.
"""
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND = os.path.join(ROOT, "scripts", "trsub", "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

import trsub  # noqa: E402

SRT = (
    "1\n00:00:10,000 --> 00:00:12,500\nMerhaba dünya\n\n"
    "2\n00:01:05,250 --> 00:01:07,000\nİkinci satır\n"
)
VTT = "WEBVTT\n\n00:00:10.000 --> 00:00:12.500\nMerhaba\n"
ASS = (
    "[Script Info]\nTitle: t\n\n[Events]\n"
    "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    "Dialogue: 0,0:00:10.00,0:00:12.50,Default,,0,0,0,,Merhaba\n"
)


class LocalSubtitleMechanics(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="trsub-test-")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def write(self, name, text):
        p = os.path.join(self.dir, name)
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        return p

    def read(self, path):
        with open(path, encoding="utf-8-sig") as f:
            return f.read()

    # ---------------- resync ----------------
    def test_resync_shifts_srt_and_keeps_cue_numbers(self):
        p = self.write("a.srt", SRT)
        out = trsub.cmd_resync({"cmd": "resync", "path": p, "delta": 1.5})
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["shifted"], 2)
        text = self.read(p)
        self.assertIn("1\n00:00:11,500 --> 00:00:14,000", text)
        self.assertIn("2\n00:01:06,750 --> 00:01:08,500", text)

    def test_resync_creates_single_backup(self):
        p = self.write("a.srt", SRT)
        trsub.cmd_resync({"cmd": "resync", "path": p, "delta": 1})
        bak = p + ".bak"
        self.assertTrue(os.path.isfile(bak))
        original = self.read(bak)
        trsub.cmd_resync({"cmd": "resync", "path": p, "delta": 1})
        self.assertEqual(self.read(bak), original, "yedek ikinci kaydırmada ezilmemeli")

    def test_resync_negative_clamps_at_zero(self):
        p = self.write("a.srt", SRT)
        out = trsub.cmd_resync({"cmd": "resync", "path": p, "delta": -30})
        self.assertTrue(out["ok"])
        self.assertIn("00:00:00,000 --> 00:00:00,000", self.read(p))

    def test_resync_vtt_uses_dot_separator(self):
        p = self.write("a.vtt", VTT)
        trsub.cmd_resync({"cmd": "resync", "path": p, "delta": -2})
        text = self.read(p)
        self.assertTrue(text.startswith("WEBVTT"))
        self.assertIn("00:00:08.000 --> 00:00:10.500", text)

    def test_resync_ass_only_touches_dialogue(self):
        p = self.write("a.ass", ASS)
        out = trsub.cmd_resync({"cmd": "resync", "path": p, "delta": -2})
        self.assertEqual(out["shifted"], 1)
        text = self.read(p)
        self.assertIn("[Script Info]", text)
        self.assertIn("Dialogue: 0,0:00:08.00,0:00:10.50,Default,,0,0,0,,Merhaba", text)

    def test_resync_missing_file_reports_error(self):
        out = trsub.cmd_resync({"cmd": "resync", "path": os.path.join(self.dir, "yok.srt"), "delta": 1})
        self.assertFalse(out["ok"])
        self.assertIn("bulunamadı", out["error"])

    # ---------------- restore ----------------
    def test_restore_backup_brings_original_back(self):
        p = self.write("a.srt", SRT)
        trsub.cmd_resync({"cmd": "resync", "path": p, "delta": 5})
        self.assertNotEqual(self.read(p), SRT)
        out = trsub.cmd_restore_backup({"cmd": "restore_backup", "path": p})
        self.assertTrue(out["ok"], out)
        self.assertEqual(self.read(p), SRT)

    def test_restore_without_backup_is_explained(self):
        p = self.write("a.srt", SRT)
        out = trsub.cmd_restore_backup({"cmd": "restore_backup", "path": p})
        self.assertFalse(out["ok"])
        self.assertIn(".bak", out["error"])

    # ---------------- ffmpeg yoksa anlaşılır hata ----------------
    def test_extract_without_ffmpeg_gives_actionable_error(self):
        p = self.write("movie.mkv", "x")
        out = trsub.cmd_extract_subs({"cmd": "extract_subs", "path": p, "media": {"path": p}})
        if trsub.find_ffmpeg({}):
            self.skipTest("bu makinede ffmpeg kurulu")
        self.assertFalse(out["ok"])
        self.assertIn("ffmpeg", out["error"])

    def test_probe_without_ffprobe_does_not_crash(self):
        if trsub.find_ffprobe({}):
            self.skipTest("bu makinede ffprobe kurulu — 'araç yok' yolu test edilemez")
        p = self.write("movie.mkv", "x")
        out = trsub.cmd_probe_subs({"cmd": "probe_subs", "path": p})
        self.assertTrue(out["ok"])
        self.assertEqual(out["tracks"], [])
        self.assertIn("ffmpeg", out)

    # ---------------- dil kontrolü ----------------
    def test_language_check_detects_turkish(self):
        p = self.write("tr.srt", SRT)
        out = trsub.cmd_set_machine({"cmd": "check_language", "path": p})
        self.assertTrue(out["ok"])
        self.assertGreater(out["tur_chars"], 0)
        self.assertIn("Türkçe", out["verdict"])

    # ---------------- sahte ffmpeg ile uçtan uca çıkarma ----------------
    @unittest.skipIf(os.name == "nt" or sys.platform.startswith("win"), "sahte ffmpeg POSIX shell script — Windows'ta atlanır")
    def test_extract_with_fake_ffmpeg_writes_srt(self):
        import stat
        fake = os.path.join(self.dir, "ffmpeg")
        with open(fake, "w", encoding="utf-8") as f:
            f.write('#!/bin/sh\n'
                    'for a in "$@"; do out="$a"; done\n'
                    'printf "1\\n00:00:01,000 --> 00:00:02,000\\nMerhaba\\n" > "$out"\n')
        os.chmod(fake, os.stat(fake).st_mode | stat.S_IEXEC)
        video = self.write("Film.2024.1080p.mkv", "x")
        cfg = {"ffmpeg_path": fake, "save_next_to_video": "yes"}
        out = trsub.cmd_extract_subs({"cmd": "extract_subs", "path": video,
                                      "media": {"path": video, "filename": "Film.2024.1080p.mkv",
                                                "dir": self.dir},
                                      "config": cfg})
        self.assertTrue(out["ok"], out)
        self.assertTrue(os.path.isfile(out["path"]))
        self.assertTrue(out["path"].endswith(".srt"))
        with open(out["path"], encoding="utf-8-sig") as f:
            self.assertIn("Merhaba", f.read())

    @unittest.skipIf(os.name == "nt" or sys.platform.startswith("win"), "sahte ffprobe POSIX shell script — Windows'ta atlanır")
    def test_probe_parses_fake_ffprobe_json(self):
        import stat
        fake = os.path.join(self.dir, "ffprobe")
        payload = ('{"streams":[{"index":2,"codec_name":"subrip",'
                   '"tags":{"language":"tur","title":"Turkce"}},'
                   '{"index":3,"codec_name":"subrip","tags":{"language":"eng"}}]}')
        with open(fake, "w", encoding="utf-8") as f:
            f.write('#!/bin/sh\nprintf %s ' + "'" + payload.replace("'", "") + "'" + '\n')
        os.chmod(fake, os.stat(fake).st_mode | stat.S_IEXEC)
        video = self.write("Film.2024.mkv", "x")
        out = trsub.cmd_probe_subs({"cmd": "probe_subs", "path": video,
                                    "config": {"ffmpeg_path": fake}})
        self.assertTrue(out["ok"], out)
        self.assertEqual(len(out["tracks"]), 2)
        self.assertTrue(out["tracks"][0]["tr"])
        self.assertFalse(out["tracks"][1]["tr"])

    def test_handlers_are_registered(self):
        for cmd in ("resync", "restore_backup", "probe_subs", "extract_subs", "check_language"):
            self.assertIn(cmd, trsub.HANDLERS)


if __name__ == "__main__":
    unittest.main()


class NoOverwriteTest(unittest.TestCase):
    """#4: İndirilen altyazı hiçbir zaman var olan dosyanın üstüne yazmamalı."""

    def setUp(self):
        import tempfile
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        import shutil
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_same_content_is_not_duplicated(self):
        import core
        txt = "1\n00:00:01,000 --> 00:00:02,000\nMerhaba\n"
        p1, created1 = core.write_subtitle(txt, self.dir, "Film.2010", tag="subdl")
        p2, created2 = core.write_subtitle(txt, self.dir, "Film.2010", tag="subdl")
        self.assertTrue(created1)
        self.assertEqual(p1, p2)
        self.assertFalse(created2, "aynı içerik ikinci kez yazıldı")

    def test_different_content_gets_new_name(self):
        import core
        txt = "1\n00:00:01,000 --> 00:00:02,000\nMerhaba\n"
        p1, _ = core.write_subtitle(txt, self.dir, "Film.2010", tag="subdl")
        p2, created2 = core.write_subtitle(txt.replace("Merhaba", "Selam"),
                                           self.dir, "Film.2010", tag="subdl")
        self.assertTrue(created2)
        self.assertNotEqual(p1, p2, "var olan dosyanın üstüne yazıldı")
        with open(p1, encoding="utf-8-sig") as f:
            self.assertEqual(f.read(), txt, "orijinal dosya bozuldu")

    def test_repeated_downloads_keep_numbering(self):
        import core
        base = "1\n00:00:01,000 --> 00:00:02,000\nA\n"
        paths = set()
        for i in range(4):
            p, created = core.write_subtitle(base + str(i), self.dir, "Film", tag="t")
            self.assertTrue(created)
            paths.add(p)
        self.assertEqual(len(paths), 4, "yinelenen indirme aynı ada düştü")
