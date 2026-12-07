# mpv-trsub v1.0.2

## Türkçe

Bu sürüm, mpv.net altyazı menüsünü daha sade ve tutarlı hale getirir. Tam paket Windows kurucusu ve mpv/uosc bileşenleri v1.0.1'deki kapsamıyla devam eder.

### Arayüz yenilikleri

- Ana menüdeki film/dizi arama satırı kısaltıldı; tıklayınca ayrı, sade bir arama ekranı açılır.
- Kaynak kontrolü ve yeniden arama, **Diğer işlemler** alt menüsünde toplandı.
- Uzun açıklamalar sürekli görünmez; eylem ikonlarının üzerine gelince Türkçe açıklamaları gösterilir.
- Arama ekranında yalnız **Ara** ve **Geri** eylemleri görünür. Yazarken otomatik arama başlatılmaz; gönderim açıkça yapılır.

### İndirilebilir dosyalar

- **`mpv-trsub-setup.exe`** — Windows için tam paket kurulum.
- **`mpv-trsub.zip`** — Elle kurulum veya inceleme için kaynak paket.

Kurulumdan sonra mpv.net'i yeniden başlatın. Ayrıntılar için `README.md` dosyasına bakın.

### Doğrulama ve bilinen sınırlamalar

Python birim testleri, Lua entegrasyon harness'i, PowerShell kurulum/yükseltme testleri ve Windows CI NSIS EXE kurulum/kaldırma smoke testleri geçti. Gerçek mpv.net GUI'sinde bu arayüz değişikliği elle test edilmedi. SubSource deneyseldir ve yalnızca mock testleriyle doğrulanmıştır.

## English

This release makes the mpv.net subtitle menu cleaner and more consistent. The full Windows installer and mpv/uosc bundle remain as in v1.0.1.

### UI changes

- The movie/series search row is shorter and opens a focused, separate search screen.
- Source checks and rescans are grouped under **More actions**.
- Long descriptions are hidden by default; hovering action icons reveals their Turkish explanations.
- The search screen shows only **Search** and **Back** actions. Typing does not start a search automatically; submission is explicit.

### Downloads

- **`mpv-trsub-setup.exe`** — Full Windows bundle installer.
- **`mpv-trsub.zip`** — Source package for manual installation or inspection.

Restart mpv.net after installation. See `README.md` for details.

### Verification and known limitations

Python unit tests, the Lua integration harness, PowerShell install/upgrade checks, and Windows CI NSIS EXE install/uninstall smoke tests passed. This UI change has not been manually tested in the mpv.net GUI. SubSource is experimental and has only been validated with mock tests.
