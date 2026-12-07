# mpv-trsub v1.0.3

## Türkçe

**Çeviri/altyazı kısayol düğmesi düzeltildi.** uosc alt kontrol çubuğundaki çeviri ikonuna tıklanınca artık trsub altyazı menüsü açılır. Düğme, menü işlevine doğrudan kayıtlı `trsub-menu` mesajıyla bağlandı.

v1.0.2'de eklenen sade menü, ayrı arama ekranı ve ikon üstü açıklamalar korunmuştur. Tam paket Windows kurucusu değişmedi.

### İndirilebilir dosyalar

- **`mpv-trsub-setup.exe`** — Windows için tam paket kurulum.
- **`mpv-trsub.zip`** — Elle kurulum veya inceleme için kaynak paket.

Kurulumdan sonra mpv.net'i yeniden başlatın. Ayrıntılar için `README.md` dosyasına bakın.

### Doğrulama ve bilinen sınırlamalar

Python testleri, Lua entegrasyon harness'i ve Windows CI kurulum/kaldırma smoke testleri geçti. Düğme bağlantısı, kayıtlı script mesajını ve paketlenmiş `uosc.conf` satırını test ederek doğrulandı; gerçek mpv.net GUI'sinde bu son düzeltme elle denenmedi. SubSource deneyseldir ve yalnızca mock testleriyle doğrulanmıştır.

## English

**Fixed the translate/subtitle shortcut button.** Clicking the translate icon in uosc's bottom control bar now opens the trsub subtitle menu. The button now invokes the registered `trsub-menu` script message directly.

The streamlined menu, focused search screen, and hover explanations from v1.0.2 are retained. The full Windows installer bundle is unchanged.

### Downloads

- **`mpv-trsub-setup.exe`** — Full Windows bundle installer.
- **`mpv-trsub.zip`** — Source package for manual installation or inspection.

Restart mpv.net after installation. See `README.md` for details.

### Verification and known limitations

Python tests, the Lua integration harness, and Windows CI install/uninstall smoke tests passed. The button route was verified against the registered script message and packaged `uosc.conf` entry; this final fix was not manually tested in the mpv.net GUI. SubSource is experimental and has only been validated with mock tests.
