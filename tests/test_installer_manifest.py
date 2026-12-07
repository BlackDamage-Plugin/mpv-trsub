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
        self.assertIn('File /r "..\\scripts\\trsub\\*.*"', text)
        self.assertNotIn('File "..\\scripts\\trsub.lua"', text)
        self.assertNotIn('File "..\\scripts\\uosc.lua"', text)
        self.assertFalse((ROOT / "scripts" / "trsub.lua").exists(), "scripts/trsub.lua crashes real mpv (mp.get_script_directory() is nil)")
        self.assertFalse((ROOT / "scripts" / "uosc.lua").exists(), "scripts/uosc.lua crashes real mpv (mp.get_script_directory() is nil)")
        self.assertIn('IfFileExists "$INSTDIR\\script-opts\\trsub.conf" trsub_config_exists', text)
        self.assertNotIn('Delete "$INSTDIR\\script-opts\\trsub.conf"', text)
        self.assertIn('RMDir /r "$INSTDIR\\scripts\\trsub"', text)

    def test_installer_bundles_full_mpv_net_setup(self):
        text = SCRIPT.read_text(encoding="utf-8")
        for required in (
            'File /r "..\\scripts\\uosc\\*.*"',
            'File "..\\fonts\\uosc_icons.otf"',
            'File "..\\fonts\\uosc_textures.ttf"',
            'File "..\\script-opts\\uosc.conf"',
            'File "..\\scripts\\crop_stretch.lua"',
            'File "..\\scripts\\autoload.lua"',
            'File "..\\scripts\\quality-menu.lua"',
            'File "..\\scripts\\sponsorblock.lua"',
            'File "..\\scripts\\thumbfast.lua"',
            'File "..\\mpv.conf"',
            'File "..\\input.conf"',
        ):
            self.assertIn(required, text)


if __name__ == "__main__":
    unittest.main()
