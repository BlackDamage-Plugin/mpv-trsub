# -*- coding: utf-8 -*-
"""
Dahili altyazı zamanlama eşitleme motoru (LAPSE + alass + opsiyonel ffsubsync).

Tasarım ilkeleri:
- Orijinal altyazı ve video dosyasına ASLA dokunulmaz; çıktı ayrı bir '.synced.<ext>'
  dosyasına yazılır, böylece tek tıkla geri alma (undo) her zaman garantidir.
- Shell kullanılmaz (yalnızca argüman dizileri), Windows Unicode yolları desteklenir.
- Dahili motorlar scripts/trsub/bin/ altında aranır (sistem PATH'i gerekmez).
"""
import ctypes
import json
import os
import re
import shutil
import subprocess
import tempfile
import time

from core import log

_TEXT_EXTS = (".srt", ".ass", ".ssa", ".vtt", ".sub")
_IMAGE_CODECS = ("hdmv_pgs_subtitle", "dvd_subtitle", "dvb_subtitle", "xsub")
_SRT_TS_RE = re.compile(r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{3})")
_ASS_TS_RE = re.compile(r"^Dialogue:\s*[^,]*,(\d+):(\d{2}):(\d{2})\.(\d{2}),(\d+):(\d{2}):(\d{2})\.(\d{2}),", re.M)


def _no_window_flags():
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


class _WinJobObject(object):
    """Windows Job Object with KILL_ON_JOB_CLOSE so child trees die if parent exits/cancels."""
    def __init__(self):
        self.handle = None
        if os.name != "nt":
            return
        try:
            k32 = ctypes.windll.kernel32
            k32.CreateJobObjectW.restype = ctypes.c_void_p
            k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
            h = k32.CreateJobObjectW(None, None)
            if not h:
                return

            class _IO_COUNTERS(ctypes.Structure):
                _fields_ = [(n, ctypes.c_uint64) for n in (
                    "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
                    "ReadTransferCount", "WriteTransferCount", "OtherTransferCount",
                )]

            class _BASIC_LIMIT(ctypes.Structure):
                _fields_ = [
                    ("PerProcessUserTimeLimit", ctypes.c_int64),
                    ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", ctypes.c_uint32),
                    ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t),
                    ("ActiveProcessLimit", ctypes.c_uint32),
                    ("Affinity", ctypes.c_size_t),
                    ("PriorityClass", ctypes.c_uint32),
                    ("SchedulingClass", ctypes.c_uint32),
                ]

            class _EXTENDED_LIMIT(ctypes.Structure):
                _fields_ = [
                    ("BasicLimitInformation", _BASIC_LIMIT),
                    ("IoInfo", _IO_COUNTERS),
                    ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t),
                ]

            info = _EXTENDED_LIMIT()
            info.BasicLimitInformation.LimitFlags = 0x00002000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            k32.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
            k32.SetInformationJobObject.restype = ctypes.c_int
            if k32.SetInformationJobObject(h, 9, ctypes.byref(info), ctypes.sizeof(info)):
                self.handle = h
            else:
                k32.CloseHandle(h)
        except Exception:
            self.handle = None

    def assign(self, proc):
        if not self.handle or os.name != "nt":
            return False
        try:
            k32 = ctypes.windll.kernel32
            k32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            k32.AssignProcessToJobObject.restype = ctypes.c_int
            return bool(k32.AssignProcessToJobObject(self.handle, ctypes.c_void_p(int(proc._handle))))
        except Exception:
            return False

    def terminate_and_close(self):
        if not self.handle or os.name != "nt":
            return
        try:
            k32 = ctypes.windll.kernel32
            k32.TerminateJobObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
            k32.TerminateJobObject(self.handle, 1)
            k32.CloseHandle(self.handle)
        except Exception:
            pass
        self.handle = None


def _kill_pid_tree(pid):
    if not pid:
        return
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(int(pid))],
                capture_output=True, timeout=10, creationflags=_no_window_flags(),
            )
        except Exception:
            pass
    else:
        try:
            os.kill(int(pid), 9)
        except Exception:
            pass


def _run_managed(cmd, env=None, timeout=360):
    """Shell'siz alt süreç çalıştırır; iptal/zaman aşımı/üst süreç kapanışında yalnızca kendi ağacını öldürür."""
    job = _WinJobObject()
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        creationflags=_no_window_flags(),
    )
    job.assign(proc)
    try:
        stdout, stderr = proc.communicate(timeout=timeout)
        return proc.returncode, stdout or "", stderr or ""
    except subprocess.TimeoutExpired:
        job.terminate_and_close()
        _kill_pid_tree(proc.pid)
        try:
            proc.communicate(timeout=5)
        except Exception:
            pass
        raise
    except BaseException:
        job.terminate_and_close()
        _kill_pid_tree(proc.pid)
        raise
    finally:
        job.terminate_and_close()


def _bin_root():
    # scripts/trsub/backend/sync.py -> scripts/trsub/bin
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bin")


def locate_engines(cfg=None):
    """Dahili veya sistemde kurulu senkron motorlarını bulur."""
    cfg = cfg or {}
    root = _bin_root()
    ext = ".exe" if os.name == "nt" else ""

    lapse = (cfg.get("lapse_path") or "").strip()
    if not lapse or not os.path.isfile(lapse):
        cand = os.path.join(root, "lapse", "lapse" + ext)
        lapse = cand if os.path.isfile(cand) else (shutil.which("lapse") or "")

    alass = (cfg.get("alass_path") or "").strip()
    if not alass or not os.path.isfile(alass):
        cand = os.path.join(root, "alass", "bin", "alass-cli" + ext)
        alass = cand if os.path.isfile(cand) else (shutil.which("alass-cli") or shutil.which("alass") or "")

    ffmpeg = (cfg.get("ffmpeg_path") or "").strip()
    if not ffmpeg or not os.path.isfile(ffmpeg):
        cand = os.path.join(root, "alass", "ffmpeg", "bin", "ffmpeg" + ext)
        ffmpeg = cand if os.path.isfile(cand) else (shutil.which("ffmpeg") or "")

    ffprobe = (cfg.get("ffprobe_path") or "").strip()
    if not ffprobe or not os.path.isfile(ffprobe):
        cand = os.path.join(root, "alass", "ffmpeg", "bin", "ffprobe" + ext)
        ffprobe = cand if os.path.isfile(cand) else (shutil.which("ffprobe") or "")

    ffsubsync = (cfg.get("ffsubsync_path") or "").strip()
    if not ffsubsync or not os.path.isfile(ffsubsync):
        ffsubsync = shutil.which("ffs") or shutil.which("ffsubsync") or ""

    return {
        "lapse": lapse,
        "alass": alass,
        "ffmpeg": ffmpeg,
        "ffprobe": ffprobe,
        "ffsubsync": ffsubsync,
    }


def extract_cue_starts_ms(path):
    """SRT/VTT veya ASS/SSA dosyasındaki satır başlangıç zamanlarını ms listesi olarak döndürür."""
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError:
        return []
    text = raw.decode("utf-8-sig", "replace")
    starts = []
    for m in _SRT_TS_RE.finditer(text):
        h, mi, s, ms = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
        starts.append(((h * 3600 + mi * 60 + s) * 1000) + ms)
    if starts:
        return starts
    for m in _ASS_TS_RE.finditer(text):
        h, mi, s, cs = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
        starts.append(((h * 3600 + mi * 60 + s) * 1000) + cs * 10)
    return starts


def validate_synced_file(orig_path, synced_path):
    """Eşitlenmiş dosyanın bozulmadığını, satır kaybı olmadığını ve ASS başlıklarını doğrular."""
    if not synced_path or not os.path.isfile(synced_path):
        return False, "çıktı dosyası oluşmadı", 0, 0
    if os.path.getsize(synced_path) < 16:
        return False, "çıktı dosyası boş", 0, 0

    orig_cues = extract_cue_starts_ms(orig_path)
    out_cues = extract_cue_starts_ms(synced_path)
    if orig_cues and len(out_cues) < max(1, int(len(orig_cues) * 0.5)):
        return False, "satır sayısı bozuldu (%d -> %d)" % (len(orig_cues), len(out_cues)), len(orig_cues), len(out_cues)

    ext = os.path.splitext(orig_path)[1].lower()
    if ext in (".ass", ".ssa"):
        with open(synced_path, "rb") as fh:
            head = fh.read(4096).decode("utf-8-sig", "replace")
        if "[Events]" not in head and "[Script Info]" not in head:
            return False, "ASS/SSA başlığı kayboldu", len(orig_cues), len(out_cues)

    return True, "", len(orig_cues), len(out_cues)


def median_shift_ms(orig_path, synced_path):
    """İki altyazı arasındaki medyan kaymayı (ms) hesaplar."""
    a = extract_cue_starts_ms(orig_path)
    b = extract_cue_starts_ms(synced_path)
    n = min(len(a), len(b))
    if n == 0:
        return None
    diffs = sorted(b[i] - a[i] for i in range(n))
    return diffs[n // 2]


def _extract_embedded_sub(ffmpeg, video_path, sub_ff_index, sub_codec, work_dir):
    if not ffmpeg:
        return None, "gömülü altyazıyı çıkarmak için FFmpeg bulunamadı"
    codec = (sub_codec or "").lower()
    if codec in _IMAGE_CODECS:
        return None, "görüntü tabanlı altyazı (%s) otomatik eşitlenemez" % codec
    ext = ".ass" if codec in ("ass", "ssa") else (".vtt" if "webvtt" in codec else ".srt")
    out_path = os.path.join(work_dir, "embedded_src" + ext)
    cmd = [ffmpeg, "-y", "-v", "error", "-i", video_path, "-map", "0:%d" % int(sub_ff_index), out_path]
    rc, _, err_txt = _run_managed(cmd, timeout=120)
    if rc != 0 or not os.path.isfile(out_path) or os.path.getsize(out_path) < 16:
        return None, "gömülü altyazı çıkarılamadı: " + (err_txt or "").strip()[:120]
    return out_path, ""


def _run_lapse(lapse_exe, video_path, sub_in, sub_out, audio_track=None, timeout=360):
    cmd = [
        lapse_exe, video_path, sub_in,
        "--output", sub_out,
        "--no-backup",
        "--no-sidecar",
        "--json",
        "--quiet",
    ]
    if audio_track is not None:
        try:
            idx = max(0, int(audio_track))
            cmd.extend(["--audio-track", str(idx)])
        except Exception:
            pass
    t0 = time.time()
    rc, out_txt, err_txt = _run_managed(cmd, timeout=timeout)
    elapsed = round(time.time() - t0, 2)
    meta = {}
    for line in reversed((out_txt or "").splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                meta = json.loads(line)
                break
            except Exception:
                pass
    verdict = str(meta.get("verdict") or "").lower()
    unchanged = bool(meta.get("unchanged"))
    ok = rc == 0 and (os.path.isfile(sub_out) or unchanged)
    return {
        "engine": "lapse",
        "ok": ok,
        "rc": rc,
        "verdict": verdict,
        "unchanged": unchanged,
        "meta": meta,
        "elapsed": elapsed,
        "output": sub_out if os.path.isfile(sub_out) else "",
        "error": (err_txt or out_txt or "").strip()[:240] if not ok else "",
    }


def _run_alass(alass_exe, ffmpeg, ffprobe, video_path, sub_in, sub_out, timeout=360):
    env = os.environ.copy()
    if ffmpeg:
        env["ALASS_FFMPEG_PATH"] = ffmpeg
    if ffprobe:
        env["ALASS_FFPROBE_PATH"] = ffprobe
    cmd = [alass_exe, video_path, sub_in, sub_out]
    t0 = time.time()
    rc, out_txt, err_txt = _run_managed(cmd, env=env, timeout=timeout)
    elapsed = round(time.time() - t0, 2)
    ok = rc == 0 and os.path.isfile(sub_out) and os.path.getsize(sub_out) > 16
    return {
        "engine": "alass",
        "ok": ok,
        "rc": rc,
        "verdict": "ok" if ok else "error",
        "unchanged": False,
        "elapsed": elapsed,
        "output": sub_out if ok else "",
        "error": (err_txt or out_txt or "").strip()[:240] if not ok else "",
    }


def _run_ffsubsync(ffs_exe, video_path, sub_in, sub_out, timeout=360):
    cmd = [ffs_exe, video_path, "-i", sub_in, "-o", sub_out, "--vad", "webrtc"]
    t0 = time.time()
    rc, out_txt, err_txt = _run_managed(cmd, timeout=timeout)
    elapsed = round(time.time() - t0, 2)
    ok = rc == 0 and os.path.isfile(sub_out) and os.path.getsize(sub_out) > 16
    return {
        "engine": "ffsubsync",
        "ok": ok,
        "rc": rc,
        "verdict": "ok" if ok else "error",
        "unchanged": False,
        "elapsed": elapsed,
        "output": sub_out if ok else "",
        "error": (err_txt or out_txt or "").strip()[:240] if not ok else "",
    }


def _pick_output_destination(sub_path, video_path, cache_dir):
    """Orijinal altyazıyı bozmadan yanına veya önbelleğe '.synced.<ext>' yolu üretir."""
    ext = os.path.splitext(sub_path)[1] or ".srt"
    base_name = os.path.splitext(os.path.basename(sub_path))[0]
    base_name = re.sub(r"\.synced$", "", base_name, flags=re.I)
    target_dir = os.path.dirname(sub_path) or os.path.dirname(video_path) or cache_dir
    cand = os.path.join(target_dir, "%s.synced%s" % (base_name, ext))
    try:
        os.makedirs(target_dir, exist_ok=True)
        with open(cand + ".trsub_test", "wb") as f:
            f.write(b"1")
        os.remove(cand + ".trsub_test")
        return cand
    except OSError:
        sync_cache = os.path.join(cache_dir or tempfile.gettempdir(), "sync")
        os.makedirs(sync_cache, exist_ok=True)
        return os.path.join(sync_cache, "%s.synced%s" % (base_name, ext))


def _slice_sub_to_window(sub_path, max_sec, out_path):
    """Büyük 4K dosyalar için altyazının ilk max_sec saniyedeki satırlarını geçici dosyaya keser."""
    try:
        with open(sub_path, "r", encoding="utf-8-sig", errors="replace") as fh:
            raw = fh.read().replace("\r\n", "\n")
    except OSError:
        return 0
    ext = os.path.splitext(sub_path)[1].lower()
    if ext in (".ass", ".ssa"):
        kept = []
        cues = 0
        for line in raw.splitlines():
            m = _ASS_TS_RE.match(line)
            if m:
                sec = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
                if sec < max_sec:
                    kept.append(line)
                    cues += 1
            else:
                kept.append(line)
        if cues >= 12:
            with open(out_path, "w", encoding="utf-8") as fh:
                fh.write("\n".join(kept) + "\n")
        return cues

    kept = []
    for blk in re.split(r"\n{2,}", raw.strip()):
        m = _SRT_TS_RE.search(blk)
        if not m:
            continue
        sec = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
        if sec < max_sec:
            kept.append(blk)
    if len(kept) >= 12:
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write("\n\n".join(kept) + "\n")
    return len(kept)


def _try_fast_large_file_sync(engines, video_path, work_in, work_dir, audio_track=None, timeout=180):
    """15 GB+ 4K Remux dosyalarda ilk 12 dk sesi çıkarıp LAPSE ile hızlı ve güvenilir sabit kayma ölçer."""
    if not engines.get("ffmpeg") or not engines.get("lapse"):
        return None
    ext = os.path.splitext(work_in)[1].lower()
    if ext not in (".srt", ".ass", ".ssa"):
        return None
    window_sec = 720
    sliced = os.path.join(work_dir, "window_sub" + ext)
    cues = _slice_sub_to_window(work_in, window_sec - 5, sliced)
    if cues < 12:
        return None

    wav = os.path.join(work_dir, "window_audio.wav")
    amap = "0:a:%d" % max(0, int(audio_track)) if audio_track is not None else "0:a:0"
    ff_cmd = [
        engines["ffmpeg"], "-y", "-v", "error", "-i", video_path,
        "-map", amap, "-vn", "-sn", "-dn", "-t", str(window_sec),
        "-ac", "1", "-ar", "16000", wav,
    ]
    t0 = time.time()
    rc, _, err_txt = _run_managed(ff_cmd, timeout=min(120, timeout))
    if rc != 0 or not os.path.isfile(wav) or os.path.getsize(wav) < 32000:
        return {"engine": "lapse-fast4k", "ok": False, "verdict": "ffmpeg_error",
                "elapsed": round(time.time() - t0, 2), "error": (err_txt or "ses çıkarılamadı")[:160]}

    lp_cmd = [engines["lapse"], wav, sliced, "nosplit", "--dry-run", "--json", "--quiet"]
    rc2, out_txt, err_txt2 = _run_managed(lp_cmd, timeout=60)
    elapsed = round(time.time() - t0, 2)
    meta = {}
    for line in reversed((out_txt or "").splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                meta = json.loads(line)
                break
            except Exception:
                pass
    verdict = str(meta.get("verdict") or "").lower()
    if verdict != "solid":
        return {"engine": "lapse-fast4k", "ok": False, "verdict": verdict or "unsure",
                "elapsed": elapsed, "error": (err_txt2 or "hızlı 4K penceresi kesin değil")[:160]}

    offset_ms = int(round(float(meta.get("offset_ms") or 0)))
    if abs(offset_ms) < 60:
        return {"engine": "lapse-fast4k", "ok": True, "verdict": "solid", "unchanged": True,
                "offset_ms": offset_ms, "elapsed": elapsed, "output": "", "error": ""}

    shifted_out = os.path.join(work_dir, "out_fast4k" + ext)
    sh_cmd = [engines["lapse"], "--shift", str(offset_ms), work_in, "--output", shifted_out, "--no-backup", "--quiet"]
    rc3, _, err_txt3 = _run_managed(sh_cmd, timeout=30)
    if rc3 != 0 or not os.path.isfile(shifted_out):
        return {"engine": "lapse-fast4k", "ok": False, "verdict": "shift_error",
                "elapsed": round(time.time() - t0, 2), "error": (err_txt3 or "kaydırma başarısız")[:160]}

    return {"engine": "lapse-fast4k", "ok": True, "verdict": "solid", "unchanged": False,
            "offset_ms": offset_ms, "elapsed": round(time.time() - t0, 2), "output": shifted_out, "error": ""}


def sync_subtitle(video_path, sub_path="", cfg=None, audio_track=None,
                  sub_external=True, sub_ff_index=None, sub_codec="", cache_dir=""):
    """
    Aktif altyazıyı videoya göre eşitler. Orijinal dosyayı değiştirmez.
    Dönüş: {"ok": bool, "status": "synced"|"already_synced"|"error", ...}
    """
    cfg = cfg or {}
    t_all = time.time()
    if not video_path or not os.path.isfile(video_path):
        return {"ok": False, "status": "error", "error": "Yerel video dosyası bulunamadı (akış/URL desteklenmez)"}

    engines = locate_engines(cfg)
    if not engines["lapse"] and not engines["alass"] and not engines["ffsubsync"]:
        return {
            "ok": False, "status": "error",
            "error": "Eşitleme motoru bulunamadı (scripts/trsub/bin/lapse veya alass eksik)",
        }

    timeout = int(cfg.get("sync_timeout") or 360)
    work_dir = tempfile.mkdtemp(prefix="trsub_sync_")
    tried = []
    try:
        # 1) Girdi altyazıyı hazırla (orijinaline dokunmadan kopyala veya gömülüden çıkar)
        if sub_external and sub_path and os.path.isfile(sub_path):
            ext = os.path.splitext(sub_path)[1].lower()
            if ext not in _TEXT_EXTS:
                return {"ok": False, "status": "error", "error": "Desteklenmeyen altyazı biçimi: " + ext}
            work_in = os.path.join(work_dir, "input" + ext)
            shutil.copy2(sub_path, work_in)
            ref_name_for_dest = sub_path
        elif not sub_external and sub_ff_index is not None:
            work_in, err = _extract_embedded_sub(engines["ffmpeg"], video_path, sub_ff_index, sub_codec, work_dir)
            if not work_in:
                return {"ok": False, "status": "error", "error": err}
            vstem = os.path.splitext(os.path.basename(video_path))[0]
            ref_name_for_dest = os.path.join(os.path.dirname(video_path), vstem + ".embedded" + os.path.splitext(work_in)[1])
        else:
            return {"ok": False, "status": "error", "error": "Eşitlenecek etkin altyazı bulunamadı"}

        ext = os.path.splitext(work_in)[1] or ".srt"
        chosen = None
        lapse_res = None

        # 1.5) Çok büyük dosyalar (15 GB+ 4K Remux): önce hızlı 12 dk ses penceresi dene (~10-20 sn)
        large_gb = float(cfg.get("sync_large_file_gb") or 15)
        try:
            vsize = os.path.getsize(video_path)
        except OSError:
            vsize = 0
        if large_gb > 0 and vsize >= int(large_gb * 1024 * 1024 * 1024):
            try:
                fast_res = _try_fast_large_file_sync(engines, video_path, work_in, work_dir,
                                                     audio_track=audio_track, timeout=timeout)
                if fast_res:
                    tried.append({"engine": fast_res["engine"], "ok": fast_res["ok"],
                                  "verdict": fast_res["verdict"], "elapsed": fast_res["elapsed"],
                                  "error": fast_res["error"]})
                    if fast_res["ok"] and fast_res.get("unchanged"):
                        return {
                            "ok": True,
                            "status": "already_synced",
                            "engine": "lapse",
                            "verdict": "solid",
                            "offset_ms": fast_res.get("offset_ms", 0),
                            "summary": "Altyazı zaten senkron (%+dms)" % int(fast_res.get("offset_ms", 0)),
                            "elapsed": round(time.time() - t_all, 2),
                            "engines_tried": tried,
                        }
                    if fast_res["ok"] and fast_res.get("output"):
                        valid, verr, cin, cout = validate_synced_file(work_in, fast_res["output"])
                        if valid:
                            chosen = ("lapse (hızlı 4K)", fast_res["output"], "solid", cin, cout)
                        else:
                            tried[-1]["error"] = verr
            except subprocess.TimeoutExpired:
                tried.append({"engine": "lapse-fast4k", "ok": False, "verdict": "timeout", "elapsed": timeout, "error": "zaman aşımı"})
            except Exception as e:
                tried.append({"engine": "lapse-fast4k", "ok": False, "verdict": "error", "elapsed": 0, "error": str(e)})

        # 2) Birincil motor: LAPSE (Silero VAD, sabit/FPS/parçalı hizalama + güven kararı)
        if not chosen and engines["lapse"]:
            lapse_out = os.path.join(work_dir, "out_lapse" + ext)
            try:
                lapse_res = _run_lapse(engines["lapse"], video_path, work_in, lapse_out,
                                       audio_track=audio_track, timeout=timeout)
                tried.append({"engine": "lapse", "ok": lapse_res["ok"], "verdict": lapse_res["verdict"],
                              "elapsed": lapse_res["elapsed"], "error": lapse_res["error"]})
                if lapse_res["unchanged"] and lapse_res["verdict"] in ("solid", ""):
                    return {
                        "ok": True,
                        "status": "already_synced",
                        "engine": "lapse",
                        "verdict": "solid",
                        "offset_ms": 0,
                        "summary": "Altyazı zaten senkron görünüyor (değişiklik gerekmedi)",
                        "elapsed": round(time.time() - t_all, 2),
                        "engines_tried": tried,
                    }
                if lapse_res["ok"] and lapse_res["output"] and lapse_res["verdict"] in ("solid", ""):
                    valid, verr, cin, cout = validate_synced_file(work_in, lapse_res["output"])
                    if valid:
                        chosen = ("lapse", lapse_res["output"], lapse_res["verdict"] or "solid", cin, cout)
                    else:
                        tried[-1]["error"] = verr
            except subprocess.TimeoutExpired:
                tried.append({"engine": "lapse", "ok": False, "verdict": "timeout", "elapsed": timeout, "error": "zaman aşımı"})
            except Exception as e:
                tried.append({"engine": "lapse", "ok": False, "verdict": "error", "elapsed": 0, "error": str(e)})

        # 3) İkincil motor / yedek: alass (LAPSE yoksa, hata verdiyse veya unsure/nothing döndüyse)
        alass_res = None
        if not chosen and engines["alass"]:
            alass_out = os.path.join(work_dir, "out_alass" + ext)
            try:
                alass_res = _run_alass(engines["alass"], engines["ffmpeg"], engines["ffprobe"],
                                       video_path, work_in, alass_out, timeout=timeout)
                tried.append({"engine": "alass", "ok": alass_res["ok"], "verdict": alass_res["verdict"],
                              "elapsed": alass_res["elapsed"], "error": alass_res["error"]})
                if alass_res["ok"] and alass_res["output"]:
                    valid, verr, cin, cout = validate_synced_file(work_in, alass_res["output"])
                    if valid:
                        chosen = ("alass", alass_res["output"], "fallback", cin, cout)
                    else:
                        tried[-1]["error"] = verr
            except subprocess.TimeoutExpired:
                tried.append({"engine": "alass", "ok": False, "verdict": "timeout", "elapsed": timeout, "error": "zaman aşımı"})
            except Exception as e:
                tried.append({"engine": "alass", "ok": False, "verdict": "error", "elapsed": 0, "error": str(e)})

        # 4) Opsiyonel 3. motor: ffsubsync (yalnızca sistemde kuruluysa ve önceki ikisi başarısızsa)
        if not chosen and engines["ffsubsync"]:
            ffs_out = os.path.join(work_dir, "out_ffsubsync" + ext)
            try:
                ffs_res = _run_ffsubsync(engines["ffsubsync"], video_path, work_in, ffs_out, timeout=timeout)
                tried.append({"engine": "ffsubsync", "ok": ffs_res["ok"], "verdict": ffs_res["verdict"],
                              "elapsed": ffs_res["elapsed"], "error": ffs_res["error"]})
                if ffs_res["ok"] and ffs_res["output"]:
                    valid, verr, cin, cout = validate_synced_file(work_in, ffs_res["output"])
                    if valid:
                        chosen = ("ffsubsync", ffs_res["output"], "fallback", cin, cout)
                    else:
                        tried[-1]["error"] = verr
            except subprocess.TimeoutExpired:
                tried.append({"engine": "ffsubsync", "ok": False, "verdict": "timeout", "elapsed": timeout, "error": "zaman aşımı"})
            except Exception as e:
                tried.append({"engine": "ffsubsync", "ok": False, "verdict": "error", "elapsed": 0, "error": str(e)})

        if not chosen:
            reasons = "; ".join("%s: %s" % (t["engine"], t.get("error") or t.get("verdict")) for t in tried)
            return {
                "ok": False,
                "status": "error",
                "error": "Güvenilir eşitleme bulunamadı (%s)" % (reasons or "bilinmeyen hata"),
                "elapsed": round(time.time() - t_all, 2),
                "engines_tried": tried,
            }

        eng_name, tmp_out, verdict, cin, cout = chosen
        shift_ms = median_shift_ms(work_in, tmp_out)
        if shift_ms is not None and abs(shift_ms) < 60:
            # 60 ms'den küçük kayma pratikte zaten senkron — yine de dosya yazmak yerine bildir
            return {
                "ok": True,
                "status": "already_synced",
                "engine": eng_name,
                "verdict": verdict,
                "offset_ms": shift_ms,
                "cues_in": cin,
                "cues_out": cout,
                "summary": "Altyazı zaten senkron (%+dms)" % shift_ms,
                "elapsed": round(time.time() - t_all, 2),
                "engines_tried": tried,
            }

        dest_path = _pick_output_destination(ref_name_for_dest, video_path, cache_dir)
        shutil.copy2(tmp_out, dest_path)
        shift_txt = ("%+.2fs" % (shift_ms / 1000.0)) if shift_ms is not None else "uyarlandı"
        log("[sync] %s ok (%s) -> %s" % (eng_name, shift_txt, dest_path))
        return {
            "ok": True,
            "status": "synced",
            "engine": eng_name,
            "verdict": verdict,
            "output_path": dest_path,
            "offset_ms": shift_ms,
            "cues_in": cin,
            "cues_out": cout,
            "summary": "%s ile eşitlendi (%s)" % (eng_name.upper() if eng_name == "lapse" else eng_name, shift_txt),
            "elapsed": round(time.time() - t_all, 2),
            "engines_tried": tried,
        }
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
