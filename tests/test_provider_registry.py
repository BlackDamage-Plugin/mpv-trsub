import io
import json
import os
import sys
import unittest
from contextlib import redirect_stdout

BACKEND = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts", "trsub", "backend")
if BACKEND not in sys.path:
    sys.path.insert(0, BACKEND)

import providers
from trsub import cli


class ProviderRegistryTests(unittest.TestCase):
    def test_registry_contains_only_current_adapters(self):
        self.assertEqual(
            providers.ALL,
            [
                "cache", "altyazidb", "altyazidb_api", "thesubtitledb", "opensubtitles", "turkcealtyazi",
                "yifysubtitles", "gestdown", "anisub", "anizium",
                "subdl", "subsource", "subtitlecat", "subf2m", "tvsubtitles", "animekalesi", "animekalesi_archive",
            ],
        )
        for retired in ("planetdp", "onsraman", "podnapisi"):
            self.assertNotIn(retired, providers.ALL)
            with self.assertRaises(KeyError):
                providers.get(retired)

    def test_thesubtitledb_is_in_default_mpv_configuration(self):
        root = os.path.dirname(os.path.dirname(__file__))
        with open(os.path.join(root, "scripts", "trsub", "main.lua"), encoding="utf-8") as f:
            lua = f.read()
        with open(os.path.join(root, "script-opts", "trsub.conf"), encoding="utf-8") as f:
            conf = f.read()
        with open(os.path.join(root, "README.md"), encoding="utf-8") as f:
            readme = f.read()
        self.assertIn('thesubtitledb = "The Subtitle DB"', lua)
        self.assertIn('providers = "cache,altyazidb,thesubtitledb,', lua)
        self.assertIn("thesubtitledb", conf)
        self.assertIn("The Subtitle DB", readme)
        for source in ("anisub", "subf2m", "tvsubtitles", "animekalesi"):
            self.assertIn(source, lua)
            self.assertIn(source, conf)

    def test_all_registered_providers_import(self):
        for name in providers.ALL:
            module = providers.get(name)
            self.assertEqual(module.NAME, name)
            self.assertTrue(module.LABEL)

    def test_cli_reports_when_only_retired_provider_is_requested(self):
        output = io.StringIO()
        with redirect_stdout(output):
            code = cli(["search", "Example Movie", "--providers", "planetdp", "--json", "--conf", "/missing/trsub.conf"])
        self.assertEqual(code, 2)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload[0]["status"], "error")
        self.assertIn("planetdp", payload[0]["error"])


if __name__ == "__main__":
    unittest.main()
