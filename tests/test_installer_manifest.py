import re
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "installer" / "mpv-trsub.iss"


class InstallerManifestTests(unittest.TestCase):
    def test_inno_setup_source_paths_exist(self):
        text = SCRIPT.read_text(encoding="utf-8")
        source_entries = re.findall(r'^Source:\s*"([^"]+)"', text, re.MULTILINE)
        self.assertTrue(source_entries)
        for source in source_entries:
            path_pattern = (SCRIPT.parent / source.replace("\\", "/"))
            matches = list(path_pattern.parent.glob(path_pattern.name))
            self.assertTrue(matches, "Missing Inno source: {}".format(source))

    def test_app_id_is_a_valid_guid_and_loader_is_installed_once(self):
        text = SCRIPT.read_text(encoding="utf-8")
        match = re.search(r"^AppId=\{\{([0-9A-Fa-f-]{36})\}", text, re.MULTILINE)
        self.assertIsNotNone(match, "AppId must be an escaped Inno Setup GUID")
        uuid.UUID(match.group(1))
        self.assertEqual(len(re.findall(r'^Source:\s*"\.\.\\scripts\\trsub\.lua"', text, re.MULTILINE)), 1)
        self.assertIn('Excludes: "trsub.lua"', text)
        self.assertIn("DefaultTypeName=trsub", text)
        self.assertIn("ArchitecturesAllowed=x64", text)


if __name__ == "__main__":
    unittest.main()
