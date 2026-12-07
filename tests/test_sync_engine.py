import os
import sys
import tempfile
import unittest
from unittest import mock

BACKEND = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts", "trsub", "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

import sync as sync_mod


SAMPLE_SRT = (
    "1\n00:00:02,000 --> 00:00:04,000\nMerhaba dunya\n\n"
    "2\n00:00:06,000 --> 00:00:08,500\nIkinci satir\n\n"
    "3\n00:00:10,000 --> 00:00:12,000\nUcuncu satir\n"
)

SHIFTED_SRT = (
    "1\n00:00:05,000 --> 00:00:07,000\nMerhaba dunya\n\n"
    "2\n00:00:09,000 --> 00:00:11,500\nIkinci satir\n\n"
    "3\n00:00:13,000 --> 00:00:15,000\nUcuncu satir\n"
)

SAMPLE_ASS = (
    "[Script Info]\nScriptType: v4.00+\n\n"
    "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    "Dialogue: 0,0:00:02.00,0:00:04.00,Default,,0,0,0,,Merhaba\n"
    "Dialogue: 0,0:00:06.50,0:00:08.50,Default,,0,0,0,,Ikinci\n"
)


class SyncEngineUnitTests(unittest.TestCase):
    def test_extract_cues_srt_and_ass(self):
        with tempfile.TemporaryDirectory() as tmp:
            srt_p = os.path.join(tmp, "a.srt")
            ass_p = os.path.join(tmp, "a.ass")
            open(srt_p, "w", encoding="utf-8").write(SAMPLE_SRT)
            open(ass_p, "w", encoding="utf-8").write(SAMPLE_ASS)
            self.assertEqual(sync_mod.extract_cue_starts_ms(srt_p), [2000, 6000, 10000])
            self.assertEqual(sync_mod.extract_cue_starts_ms(ass_p), [2000, 6500])

    def test_validate_rejects_broken_ass_and_collapsed_cues(self):
        with tempfile.TemporaryDirectory() as tmp:
            orig = os.path.join(tmp, "orig.ass")
            bad = os.path.join(tmp, "bad.ass")
            open(orig, "w", encoding="utf-8").write(SAMPLE_ASS)
            open(bad, "w", encoding="utf-8").write("Dialogue: 0,0:00:02.00,0:00:04.00,Default,,0,0,0,,Merhaba\n")
            ok, reason, _, _ = sync_mod.validate_synced_file(orig, bad)
            self.assertFalse(ok)
            self.assertIn("ASS", reason)

    def test_sync_preserves_original_and_falls_back_to_alass(self):
        with tempfile.TemporaryDirectory() as tmp:
            vid = os.path.join(tmp, "film.mkv")
            sub = os.path.join(tmp, "film.tr.srt")
            open(vid, "wb").write(b"\0" * 128)
            open(sub, "w", encoding="utf-8").write(SHIFTED_SRT)
            orig_bytes = open(sub, "rb").read()

            def fake_lapse(*a, **kw):
                return {"engine": "lapse", "ok": False, "rc": 1, "verdict": "unsure",
                        "unchanged": False, "elapsed": 0.1, "output": "", "error": "unsure"}

            def fake_alass(_exe, _ff, _fp, _v, _in, out_p, timeout=180):
                open(out_p, "w", encoding="utf-8").write(SAMPLE_SRT)
                return {"engine": "alass", "ok": True, "rc": 0, "verdict": "ok",
                        "unchanged": False, "elapsed": 0.2, "output": out_p, "error": ""}

            with mock.patch.object(sync_mod, "locate_engines", return_value={
                "lapse": "lapse.exe", "alass": "alass-cli.exe", "ffmpeg": "ffmpeg.exe", "ffprobe": "ffprobe.exe", "ffsubsync": ""
            }), mock.patch.object(sync_mod, "_run_lapse", side_effect=fake_lapse), \
                    mock.patch.object(sync_mod, "_run_alass", side_effect=fake_alass):
                res = sync_mod.sync_subtitle(vid, sub, cache_dir=tmp)

            self.assertTrue(res["ok"])
            self.assertEqual(res["status"], "synced")
            self.assertEqual(res["engine"], "alass")
            self.assertEqual(res["offset_ms"], -3000)
            self.assertTrue(res["output_path"].endswith(".synced.srt"))
            self.assertNotEqual(res["output_path"], sub)
            # Original file MUST remain byte-identical!
            self.assertEqual(open(sub, "rb").read(), orig_bytes)

    def test_image_subtitle_codec_rejected_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            vid = os.path.join(tmp, "bluray.mkv")
            open(vid, "wb").write(b"\0" * 128)
            with mock.patch.object(sync_mod, "locate_engines", return_value={
                "lapse": "lapse.exe", "alass": "alass-cli.exe", "ffmpeg": "ffmpeg.exe", "ffprobe": "ffprobe.exe", "ffsubsync": ""
            }):
                res = sync_mod.sync_subtitle(vid, "", sub_external=False, sub_ff_index=2, sub_codec="hdmv_pgs_subtitle", cache_dir=tmp)
            self.assertFalse(res["ok"])
            self.assertIn("görüntü tabanlı", res["error"])

    def test_slice_sub_to_window_srt_and_ass(self):
        with tempfile.TemporaryDirectory() as tmp:
            srt_in = os.path.join(tmp, "big.srt")
            srt_out = os.path.join(tmp, "win.srt")
            blocks = [f"{i}\n00:{i:02d}:00,000 --> 00:{i:02d}:02,000\nSatir {i}" for i in range(1, 25)]
            open(srt_in, "w", encoding="utf-8").write("\n\n".join(blocks) + "\n")
            kept = sync_mod._slice_sub_to_window(srt_in, 15 * 60, srt_out)
            self.assertEqual(kept, 14)
            self.assertTrue(os.path.isfile(srt_out))


if __name__ == "__main__":
    unittest.main()
