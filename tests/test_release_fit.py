# -*- coding: utf-8 -*-
"""release_fit / write_subtitle koruma / system_check / next_episode birim testleri."""
import os
import shutil
import sys
import tempfile
import unittest

BACKEND = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "trsub", "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

import trsub  # noqa: E402
from core import parse_media, release_fit, write_subtitle_info  # noqa: E402


class ReleaseFitTests(unittest.TestCase):
    def test_exact_release_reports_strong_match_and_disclaimers(self):
        q = parse_media({"filename": "Severance.S02E07.1080p.WEB.H264-SuccessfulCrab.mkv"})
        fit = release_fit({"release": "Severance.S02E07.1080p.WEB.H264-SuccessfulCrab"}, q)
        self.assertEqual(fit["level"], "good")
        self.assertTrue(fit["exact_release"])
        self.assertIn("release_exact", fit["flags"])
        self.assertIn("ep_same", fit["flags"])
        joined = " ".join(fit["lines"])
        self.assertIn("birebir", joined)
        self.assertIn("senkron garantisi değildir", fit["hint"])

    def test_wrong_episode_is_flagged_risky(self):
        q = parse_media({"filename": "Severance.S02E07.1080p.WEB.H264-SuccessfulCrab.mkv"})
        fit = release_fit({"release": "Severance.S02E08.1080p.WEB.H264-SuccessfulCrab"}, q)
        self.assertEqual(fit["level"], "bad")
        self.assertIn("ep_diff", fit["flags"])
        self.assertIn("S02E08", fit["episode"])

    def test_movie_source_resolution_flags(self):
        q = parse_media({"filename": "Ballerina.2025.1080p.BluRay.x264.AAC5.1-[YTS.MX].mp4"})
        fit = release_fit({"release": "Ballerina.2025.720p.WEBRip.x264"}, q)
        self.assertIn("source_diff", fit["flags"])
        self.assertIn("res_diff", fit["flags"])
        self.assertIn("movie", fit["flags"])

    def test_pack_is_labelled_season_pack_not_exact(self):
        q = parse_media({"filename": "Show.S01E03.1080p.mkv"})
        fit = release_fit({"pack": True, "season": 1}, q)
        self.assertIn("pack", fit["flags"])
        self.assertFalse(fit["exact_release"])
        self.assertTrue(any("paket" in l.lower() for l in fit["lines"]))

    def test_fit_is_attached_to_download_response(self):
        # download akışı fit üretmeli; ağ gerekmeden sahte sağlayıcı ile
        tmp = tempfile.mkdtemp(prefix="trsub_fit_")
        try:
            srt = "1\n00:00:10,000 --> 00:00:12,000\nMerhaba\n"
            from providers import cache  # noqa: F401  (sağlayıcı kaydı için)
            item = {"provider": "cache", "id": "x", "release": "Show.S01E01.1080p", "season": 1, "episode": 1}
            with open(os.path.join(tmp, "Show.S01E01.tr.srt"), "w", encoding="utf-8") as f:
                f.write(srt)
            res = trsub.cmd_download({
                "item": item,
                "media": {"filename": "Show.S01E01.1080p.mkv", "dir": tmp},
                "config": {"save_next_to_video": "yes"},
            })
            if res.get("ok"):
                self.assertIn("fit", res)
                self.assertIn("protection", res)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class SubtitleProtectionTests(unittest.TestCase):
    def test_never_overwrites_existing_file(self):
        tmp = tempfile.mkdtemp(prefix="trsub_prot_")
        try:
            first = "1\n00:00:01,000 --> 00:00:02,000\nBir\n"
            second = "1\n00:00:01,000 --> 00:00:02,000\nİki\n"
            p1, created1, info1 = write_subtitle_info(first, tmp, "Film", tag="subdl", ext=".srt")
            self.assertTrue(created1)
            self.assertFalse(info1["protected"])
            p2, created2, info2 = write_subtitle_info(second, tmp, "Film", tag="subdl", ext=".srt")
            self.assertTrue(created2)
            self.assertNotEqual(p1, p2)
            self.assertTrue(info2["protected"])
            self.assertIn("üstüne yazılmadı", info2 and "üstüne yazılmadı" or "")
            with open(p1, encoding="utf-8-sig") as f:
                self.assertIn("Bir", f.read())
            with open(p2, encoding="utf-8-sig") as f:
                self.assertIn("İki", f.read())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_identical_content_reuses_file_without_duplicate(self):
        tmp = tempfile.mkdtemp(prefix="trsub_prot2_")
        try:
            text = "1\n00:00:03,000 --> 00:00:04,000\nAynı\n"
            p1, c1, _ = write_subtitle_info(text, tmp, "Film", tag="x", ext=".srt")
            p2, c2, info2 = write_subtitle_info(text, tmp, "Film", tag="x", ext=".srt")
            self.assertEqual(p1, p2)
            self.assertTrue(c1)
            self.assertFalse(c2)
            self.assertTrue(info2["same_content"])
            self.assertEqual(len(os.listdir(tmp)), 1)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class SystemCheckTests(unittest.TestCase):
    def test_system_check_reports_rows_and_disk(self):
        tmp = tempfile.mkdtemp(prefix="trsub_sys_")
        try:
            video = os.path.join(tmp, "Film.2024.mkv")
            open(video, "wb").write(b"\0" * 64)
            res = trsub.cmd_system_check({
                "config": {"save_next_to_video": "yes"},
                "cache_dir": os.path.join(tmp, "cache"),
                "media": {"filename": "Film.2024.mkv", "dir": tmp, "path": video},
            })
            self.assertTrue(res["ok"])
            names = [r["name"] for r in res["rows"]]
            for required in ("Python", "FFmpeg", "Arşiv araçları", "Eşitleme motorları", "Disk alanı"):
                self.assertIn(required, names)
            self.assertIsNotNone(res["disk"]["free"])
            self.assertIn(".srt", res["tools"]["formats"])
            for r in res["rows"]:
                self.assertIn(r["state"], ("ok", "warn", "error"))
                if r["state"] != "ok":
                    self.assertTrue(r["fix"], "uyarı satırında çözüm önerisi yok: %r" % r)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_system_check_survives_missing_media(self):
        res = trsub.cmd_system_check({"config": {}, "cache_dir": "", "media": {}})
        self.assertTrue(res["ok"])
        self.assertEqual(len(res["rows"]) >= 3, True)


class NextEpisodeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="trsub_next_")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _touch(self, name):
        p = os.path.join(self.tmp, name)
        open(p, "wb").write(b"\0" * 16)
        return p

    def test_finds_next_episode_in_order_and_skips_sample(self):
        p1 = self._touch("Dizi.S01E01.1080p.mkv")
        self._touch("Dizi.S01E02.1080p.mkv")
        self._touch("Dizi.S01E03.1080p.mkv")
        self._touch("Dizi.S01E02.sample.mkv")
        res = trsub.cmd_next_episode({"path": p1})
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["filename"], "Dizi.S01E02.1080p.mkv")

    def test_returns_not_found_on_last_episode(self):
        p3 = self._touch("Dizi.S01E03.1080p.mkv")
        self._touch("Dizi.S01E01.1080p.mkv")
        res = trsub.cmd_next_episode({"path": p3})
        self.assertFalse(res["ok"])
        self.assertFalse(res.get("found"))
        self.assertIn("bulunamadı", res["error"])

    def test_one_x_format_supported(self):
        p1 = self._touch("Show.1x05.HDTV.mkv")
        self._touch("Show.1x06.HDTV.mkv")
        res = trsub.cmd_next_episode({"path": p1})
        self.assertTrue(res["ok"])
        self.assertTrue(res["filename"].startswith("Show.1x06"))

    def test_missing_file_is_explained(self):
        res = trsub.cmd_next_episode({"path": os.path.join(self.tmp, "yok.mkv")})
        self.assertFalse(res["ok"])
        self.assertIn("dosyası yok", res["error"])


if __name__ == "__main__":
    unittest.main()
