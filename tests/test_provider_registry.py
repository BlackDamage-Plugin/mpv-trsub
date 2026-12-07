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
                "cache", "altyazidb", "opensubtitles", "turkcealtyazi",
                "yifysubtitles", "gestdown", "anizium",
                "subdl", "subsource", "subtitlecat",
            ],
        )
        for retired in ("anisub", "planetdp", "onsraman", "podnapisi"):
            self.assertNotIn(retired, providers.ALL)
            with self.assertRaises(KeyError):
                providers.get(retired)

    def test_all_registered_providers_import(self):
        for name in providers.ALL:
            module = providers.get(name)
            self.assertEqual(module.NAME, name)
            self.assertTrue(module.LABEL)

    def test_cli_reports_when_only_retired_provider_is_requested(self):
        output = io.StringIO()
        with redirect_stdout(output):
            code = cli(["search", "Example Movie", "--providers", "anisub", "--json", "--conf", "/missing/trsub.conf"])
        self.assertEqual(code, 2)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload[0]["status"], "error")
        self.assertIn("anisub", payload[0]["error"])


if __name__ == "__main__":
    unittest.main()
