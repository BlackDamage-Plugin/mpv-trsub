import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "installer" / "mpv-trsub.nsi"


class InstallerManifestTests(unittest.TestCase):
    def test_nsis_source_paths_exist(self):
        text = SCRIPT.read_text(encoding="utf-8")
        sources = re.findall(r'^\s*File(?:\s+/r)?\s+"([^"]+)"', text, re.MULTILINE)
        self.assertTrue(sources)
        for source in sources:
            normalized = source.replace("\\", "/")
            if "*" in normalized:
                prefix = normalized.split("*", 1)[0].rstrip("/")
                self.assertTrue((SCRIPT.parent / prefix).resolve().exists(), "Missing NSIS source directory: {}".format(source))
            else:
                self.assertTrue((SCRIPT.parent / normalized).resolve().is_file(), "Missing NSIS source file: {}".format(source))

    def test_default_installer_preserves_user_config_on_uninstall(self):
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertIn('InstallDir "$APPDATA\\mpv.net"', text)
        self.assertIn('File "..\\scripts\\trsub.lua"', text)
        self.assertIn('IfFileExists "$INSTDIR\\script-opts\\trsub.conf" trsub_config_exists', text)
        self.assertNotIn('Delete "$INSTDIR\\script-opts\\trsub.conf"', text)
        self.assertIn('RMDir /r "$INSTDIR\\scripts\\trsub"', text)


if __name__ == "__main__":
    unittest.main()
