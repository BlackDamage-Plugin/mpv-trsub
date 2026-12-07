# Altyazı Eşitleme Motorları Değerlendirmesi (`SYNC_ENGINES.md`)

Bu belge, `mpv-trsub` için değerlendirilen açık kaynak altyazı zamanlama eşitleme motorlarını, hangilerinin Windows EXE/ZIP paketine dahili eklendiğini ve hangilerinin hangi somut nedenlerle hariç tutulduğunu açıklar.

## 1. Pakete Dahili Motorlar (Kullanıcı Ek Kurulum Yapmaz)

| Motor | Sürüm | Lisans | Neden Dahil Edildi? |
|---|---|---|---|
| **[LAPSE](https://github.com/Schwponaco-org/lapse)** | `v2.6.0` | GPL-3.0 (+ MIT ONNX/Silero) | Birincil motor. Windows x64 paketinde `lapse.exe`, `onnxruntime.dll` ve `silero_vad.onnx` dahili gelir (~10.5 MB sıkıştırılmış). Sabit kayma, FPS drift, parçalı/reklam arası kesimi, seçili ses izi (`--audio-track`), `.srt`/`.ass`/`.ssa`/`.vtt` destekler ve `--json` ile `solid`/`unsure`/`nothing` güven kararı döndürür. |
| **[alass](https://github.com/kaegi/alass)** | `v2.0.0` | GPL-3.0 (+ FFmpeg GPL) | İkincil / yedek motor. Windows x64 paketinde `alass-cli.exe` ile birlikte `ffmpeg.exe`, `ffprobe.exe` ve FFmpeg DLL'leri dahili gelir (~26.4 MB sıkıştırılmış). LAPSE başarısız veya kararsız kaldığında devreye girer; ayrıca dahili `ffmpeg.exe` gömülü MKV/MP4 altyazılarını çıkarmak için kullanılır. |

## 2. Opsiyonel Motor (Sistemde Kuruluysa Otomatik Kullanılır)

| Motor | Lisans | Durum |
|---|---|---|
| **[ffsubsync](https://github.com/smacke/ffsubsync)** | MIT | Sistem PATH'inde `ffs` veya `ffsubsync` kuruluysa 3. yedek motor olarak otomatik kullanılır (`--vad webrtc`). Python + NumPy + SciPy + webrtcvad bağımlılık ağacı ~120+ MB eklediği için Windows EXE'ye zorunlu olarak gömülmemiştir. |

## 3. Değerlendirilip Hariç Tutulan Motorlar ve Gerekçeleri

| Araç | Lisans | Hariç Tutulma Gerekçesi |
|---|---|---|
| **[Subaligner](https://github.com/baxtree/subaligner)** | MIT | TensorFlow/PyTorch ve büyük derin öğrenme modelleri (~1+ GB) gerektirir; hafif mpv kurulum paketi için uygun değildir. |
| **[Anchor](https://github.com/ellite/anchor-sub-sync)** | AGPL-3.0 | WhisperX/ASR + ağır CPU/GPU ve büyük model gereksinimi + AGPL-3.0 lisans yükümlülükleri. |
| **[SubSync](https://github.com/sc0ty/subsync)** | GPL-3.0 | Proje arşivlenmiş ve bakımı durmuştur; PocketSphinx + dil modelleri (~150+ MB) gerektirir. |
| **[autosubsync](https://github.com/oseiskar/autosubsync)** | MIT | scikit-learn/librosa ve eski Python bağımlılıkları gerektirir; LAPSE + alass ikilisi tarafından kapsanmaktadır. |
| **[suba](https://github.com/xy3/suba)** | — | Whisper/ağır çalışma zamanı bağımlılıkları; bağımsız Windows x64 paketi sunmuyor. |
| **[AutoSubSync](https://github.com/denizsafak/AutoSubSync)** | GPL-3.0 | Ayrı bir eşitleme motoru değil, LAPSE/alass/ffsubsync'i çağıran masaüstü arayüzüdür. |

## 4. Bilinen Sınırlar

- Görüntü tabanlı altyazılar (Blu-ray PGS / DVD VobSub `.sup`/`.idx`) gömülü hâlde otomatik metin eşitleme kapsamında değildir; seçildiğinde kullanıcıya açıkça bildirilir.
- Çok gürültülü müzik/efekt ağırlıklı sahnelerde veya yanlış bölüme ait altyazıda ses tabanlı VAD motorları güvenilir sonuç bulamayabilir; bu durumda orijinal altyazıya dokunulmaz.
- Eşitleme sonucu her zaman ayrı bir `.synced.<ext>` dosyasına yazılır; orijinal altyazı korunur ve `Alt+Z` / `↶` düğmesiyle tek tıkla geri alınabilir.
