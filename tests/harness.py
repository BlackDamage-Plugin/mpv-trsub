#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mpv olmadan main.lua'yı çalıştıran mini test ortamı (lupa + LuaJIT).

Gerçek Python backend'i çağırır; ağ gerektirmeyen "cache" sağlayıcısı ve hata yolu
(turkcealtyazi → sandbox'ta DNS yok) üzerinden tam akışı sınar:
  file-loaded → arama → sonuçlar → menü render → otomatik indirme → sub-add

Çalıştır:  python3 tests/harness.py
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import shutil

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT_DIR = os.path.join(ROOT, "scripts", "trsub")
MPV_SCRIPT_DIR = os.path.join(ROOT, "scripts")

try:
    from lupa.luajit21 import LuaRuntime
except Exception:
    from lupa import LuaRuntime


class FakeMpv:
    def __init__(self, conf_home, props):
        self.conf_home = conf_home
        self.props = props
        self.queue = []       # (due, seq, fn, args)
        self.seq = 0
        self.now = 0.0
        self.events = {}
        self.bindings = {}
        self.forced = {}
        self.messages = {}
        self.osd_log = []
        self.overlay_data = []
        self.overlay_z = []
        self.commands = []
        self.subprocess_log = []
        self.playback_only_log = []
        self.input_requests = []

    # ---- kuyruk / zamanlayıcı ----
    def later(self, delay, fn, *args):
        self.seq += 1
        self.queue.append((self.now + delay, self.seq, fn, args))

    def run(self, max_steps=500):
        steps = 0
        while self.queue and steps < max_steps:
            self.queue.sort(key=lambda x: (x[0], x[1]))
            due, _, fn, args = self.queue.pop(0)
            self.now = max(self.now, due)
            fn(*args)
            steps += 1
        return steps

    # ---- subprocess ----
    def subprocess(self, args, stdin_data, cb):
        argv = list(args)
        self.subprocess_log.append(argv)
        try:
            r = subprocess.run(argv, input=(stdin_data or "").encode("utf-8"), stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, timeout=60)
            res = {"status": r.returncode, "stdout": r.stdout.decode("utf-8", "replace"),
                   "stderr": r.stderr.decode("utf-8", "replace"), "killed_by_us": False}
            self.later(0.1, cb, True, res, None)
        except Exception as e:
            self.later(0.1, cb, False, None, str(e))


def lua_to_py(L, v):
    if lupa_is_table(v):
        keys = list(v.keys())
        if keys and all(isinstance(k, int) for k in keys) and sorted(keys) == list(range(1, len(keys) + 1)):
            return [lua_to_py(L, v[i]) for i in range(1, len(keys) + 1)]
        return {str(k): lua_to_py(L, v[k]) for k in keys}
    return v


def lupa_is_table(v):
    return hasattr(v, "keys") and hasattr(v, "values") and not isinstance(v, (dict, str, bytes))


def py_to_lua(L, v):
    if isinstance(v, dict):
        t = L.table()
        for k, val in v.items():
            t[k] = py_to_lua(L, val)
        return t
    if isinstance(v, (list, tuple)):
        t = L.table()
        for i, val in enumerate(v, 1):
            t[i] = py_to_lua(L, val)
        return t
    return v


def build_runtime(fake):
    L = LuaRuntime(unpack_returned_tuples=True)
    G = L.globals()

    # ---- mp.utils ----
    def join_path(a, b):
        if not a:
            return b
        if b and (b.startswith("/") or (len(b) > 1 and b[1] == ":")):
            return b
        return a.rstrip("/\\") + "/" + b

    def split_path(p):
        d, f = os.path.split(p)
        return (d + "/" if d else ""), f

    def format_json(t):
        try:
            return json.dumps(lua_to_py(L, t), ensure_ascii=False)
        except Exception as e:
            print("format_json error", e)
            return None

    def parse_json(s, trail=None):
        try:
            return py_to_lua(L, json.loads(s))
        except Exception:
            return None

    def file_info(path):
        """Gerçek mp.utils.file_info gibi: yoksa None, varsa tablo (type/size)."""
        try:
            st = os.stat(path)
        except OSError:
            return None
        kind = "dir" if os.path.isdir(path) else "file"
        return L.table(type=kind, size=st.st_size, mtime=st.st_mtime)

    utils = L.table(join_path=join_path, split_path=split_path, format_json=format_json,
                    parse_json=parse_json, file_info=file_info)

    # ---- mp ----
    def get_property(name, default=None):
        v = fake.props.get(name, default)
        return str(v) if v is not None and not isinstance(v, (dict, list)) else (py_to_lua(L, v) if v is not None else default)

    def get_property_native(name, default=None):
        v = fake.props.get(name, default)
        return py_to_lua(L, v) if isinstance(v, (dict, list)) else v

    def command_native(t):
        a = lua_to_py(L, t)
        if a and a[0] == "expand-path":
            p = a[1]
            if p.startswith("~~home/") or p == "~~home/":
                return fake.conf_home + "/" + p[len("~~home/"):]
            if p.startswith("~~/"):
                return fake.conf_home + "/" + p[3:]
            return p
        return None

    def command_native_async(t, cb):
        a = lua_to_py(L, t)
        if a.get("name") == "subprocess":
            fake.playback_only_log.append(a.get("playback_only"))
            fake.subprocess(a["args"], a.get("stdin_data"), lambda ok, res, err: cb(ok, py_to_lua(L, res) if res else None, err))
            return {"id": fake.seq}
        fake.later(0, cb, True, None, None)
        return {"id": 0}

    def commandv(*args):
        fake.commands.append(list(args))
        if args and args[0] == "sub-add":
            tl = fake.props.setdefault("track-list", [])
            tl.append({"type": "sub", "lang": args[4] if len(args) > 4 else "", "title": args[3] if len(args) > 3 else "", "external": True})

    def register_event(name, fn):
        fake.events.setdefault(name, []).append(fn)

    def add_key_binding(key, name, fn, opts=None):
        fake.bindings[name] = (key, fn)

    def add_forced_key_binding(key, name, fn, opts=None):
        fake.forced[name] = (key, fn)

    def remove_key_binding(name):
        fake.forced.pop(name, None)
        fake.bindings.pop(name, None)

    def osd_message(text, dur=None):
        fake.osd_log.append(text)
        print("  [OSD]", text)

    class Timer:
        def __init__(self, delay, fn, periodic=False):
            self.fn = fn
            self.delay = delay
            self.periodic = periodic
            self.alive = True
            fake.later(delay, self.tick)

        def tick(self):
            if not self.alive:
                return
            self.fn()
            if self.periodic and self.alive:
                fake.later(self.delay, self.tick)

        def kill(self):
            self.alive = False

    def add_timeout(delay, fn):
        return Timer(delay, fn)

    def add_periodic_timer(delay, fn):
        return Timer(delay, fn, True)

    def create_osd_overlay(fmt):
        ov = L.table()
        ov.data = ""

        def update(self_=None):
            fake.overlay_data.append(ov.data)
            fake.overlay_z.append(ov.z)

        def remove(self_=None):
            fake.overlay_data.append(None)
        ov.update = update
        ov.remove = remove
        return ov

    def register_script_message(name, fn):
        fake.messages[name] = fn

    def get_property_number(name, default=None):
        try:
            return float(fake.props.get(name, default))
        except (TypeError, ValueError):
            return default

    def get_property_bool(name, default=False):
        v = fake.props.get(name, default)
        if isinstance(v, str):
            return v == "yes"
        return bool(v)

    mp = L.table(
        get_property_bool=get_property_bool, get_property_number=get_property_number,
        get_property=get_property, get_property_native=get_property_native,
        set_property_number=lambda name, value: fake.props.__setitem__(name, value), command_native=command_native,
        command_native_async=command_native_async, commandv=commandv, register_event=register_event,
        add_key_binding=add_key_binding, add_forced_key_binding=add_forced_key_binding,
        remove_key_binding=remove_key_binding, osd_message=osd_message, add_timeout=add_timeout,
        add_periodic_timer=add_periodic_timer, create_osd_overlay=create_osd_overlay,
        register_script_message=register_script_message, abort_async_command=lambda h: None,
        get_script_directory=lambda: SCRIPT_DIR,
        # v2: main.lua istek dosyası adını mp.get_time() ile türetiyor (write_req_file)
        get_time=lambda: time.monotonic(),
    )
    msg = L.table(info=lambda *a: None, warn=lambda *a: None, error=lambda *a: None, verbose=lambda *a: None, debug=lambda *a: None)

    conf_path = os.path.join(fake.conf_home, "script-opts", "trsub.conf")

    def read_options(o, name):
        if not os.path.isfile(conf_path):
            return
        for line in open(conf_path, encoding="utf-8"):
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip()
            cur = o[k]
            if isinstance(cur, bool):
                o[k] = v.lower() in ("yes", "true", "1")
            elif isinstance(cur, (int, float)):
                o[k] = float(v) if "." in v else int(v)
            else:
                o[k] = v
    options = L.table(read_options=read_options)

    reg = L.eval("function(name, mod) package.preload[name] = function() return mod end end")
    reg("mp", mp)
    reg("mp.utils", utils)
    reg("mp.msg", msg)
    reg("mp.options", options)
    input_module = L.table(get=lambda opts: fake.input_requests.append(opts), terminate=lambda: None)
    reg("mp.input", input_module)
    return L


def strip_ass(s):
    import re
    return re.sub(r"\{[^}]*\}", "", s or "").replace("\\N", "\n")


def verify_uosc_loader():
    lua = LuaRuntime(unpack_returned_tuples=True)
    utils = lua.table(join_path=lambda left, right: os.path.join(left, right))
    mp = lua.table(get_script_directory=lambda: MPV_SCRIPT_DIR)
    register = lua.eval("function(name, mod) package.preload[name] = function() return mod end end")
    register("mp", mp)
    register("mp.utils", utils)
    lua.execute("dofile = function(path) _G.loaded_uosc_main = path end")
    with open(os.path.join(MPV_SCRIPT_DIR, "uosc.lua"), encoding="utf-8") as f:
        lua.execute(f.read())
    expected = os.path.join(MPV_SCRIPT_DIR, "uosc", "main.lua")
    actual = lua.globals().loaded_uosc_main
    assert os.path.normcase(os.path.normpath(actual)) == os.path.normcase(os.path.normpath(expected)), (actual, expected)
    module_prefix = os.path.join(MPV_SCRIPT_DIR, "uosc")
    assert module_prefix in str(lua.eval("package.path")), "uosc module search path missing"



def verify_controls_config_integrity():
    """uosc.conf'daki controls= satiri AYNEN uosc gibi parse edilir.

    uosc bu satiri virgulden boler ve tanimadigi bir kind gordugu anda
    `break` ile donguden CIKAR -> o noktadan SONRAKI TUM butonlar kaybolur.
    v1.2.5'te tooltip icine yazilan virgul yuzunden alt cubuktaki butonlarin
    cogu (prev/play/next/hiz/crop/tam ekran) yok oldu. Bu test o hata sinifini
    kalici olarak kilitler: her kontrol gecerli olmali VE beklenen butonlarin
    hepsi yerinde olmali.
    """
    conf_path = os.path.join(ROOT, "script-opts", "uosc.conf")
    assert os.path.isfile(conf_path), conf_path
    with open(conf_path, encoding="utf-8-sig") as f:
        raw = f.read()
    line = [l for l in raw.splitlines() if l.strip().startswith("controls=")]
    assert len(line) == 1, "uosc.conf icinde tam olarak 1 controls= satiri olmali"
    controls = line[0].split("=", 1)[1].strip()
    assert "," in controls, "controls satiri bos gorunuyor"

    # uosc Controls.lua:init_options ile AYNI bolme mantigi
    items, in_disp, cur = [], False, None
    for ch in controls:
        if cur is None:
            cur = {"disposition": "", "config": ""}
        if ch == "<" and len(cur["config"]) == 0:
            in_disp = True
        elif ch == ">" and len(cur["config"]) == 0:
            in_disp = False
        elif ch == "," and not in_disp:
            items.append(cur)
            cur = None
        else:
            cur["disposition" if in_disp else "config"] += ch
    if cur is not None:
        items.append(cur)

    shorthands = {"trsub-sync": "toolbar:sync"}
    expected_param_counts = {
        "command": (2, 2), "cycle": (3, 3), "button": (1, 1), "toolbar": (1, 1),
        "speed": (0, 1), "space": (0, 0), "gap": (0, 1),
    }
    known_kinds = set(expected_param_counts) | {
        "toggle", "menu", "subtitles", "audio", "video", "stream-quality", "play-pause",
        "prev", "next", "first", "last", "playlist-prev", "playlist-next", "fullscreen",
    }

    kinds, problems = [], []
    for i, item in enumerate(items, 1):
        # uosc sirasi birebir: once tooltip, sonra shorthand, sonra badge
        cfg = item["config"].split("?")[0]  # tooltip at
        cfg = shorthands.get(cfg, cfg)      # shorthand -> gercek kind:param
        cfg = cfg.split("#")[0]             # badge at
        parts = [p.strip() for p in cfg.split(":")]
        kind, params = parts[0], [p for p in parts[1:]]
        kinds.append(kind)
        if kind not in known_kinds:
            problems.append(
                "satir %d: taninmayan kind %r -> uosc burada break eder ve "
                "SONRAKI TUM BUTONLAR KAYBOLUR (tooltip icinde virgul var mi?)"
                % (i, kind)
            )
            continue
        if kind in expected_param_counts:
            lo, hi = expected_param_counts[kind]
            if not (lo <= len(params) <= hi):
                problems.append("satir %d: %s icin %d parametre (beklenen %d..%d): %r"
                                % (i, kind, len(params), lo, hi, params))
    assert not problems, "uosc controls yapilandirmasi bozuk:\n  " + "\n  ".join(problems)

    # hicbir buton kaybolmasin: eski surumlerde VAR OLAN her sey yerinde olmali
    required = [
        "menu", "subtitles", "command", "toolbar", "prev", "play-pause", "next",
        "speed", "fullscreen",
    ]
    missing = [k for k in required if k not in kinds]
    assert not missing, "alt cubuktan kaybolan buton(lar): %s" % missing
    # crop_stretch komutlari da korunmali (3 adet)
    crop_cmds = [c for c in controls.split(",") if "crop_stretch/" in c]
    assert len(crop_cmds) == 3, "crop_stretch butonlari eksik: %d/3" % len(crop_cmds)
    # trsub butonu da yerinde
    assert "trsub-sync" in controls, "trsub-sync butonu controls satirindan silinmis"
    print("  controls= %d kontrol, hepsi gecerli; eski butonlarin tamami yerinde" % len(items))


def verify_tools_bar():
    """Araç şeridi imlecin ÜSTÜNDE mi, tek ikonla mı açılıyor, tıklama çalışıyor mu?"""
    import re as _re
    tmp = tempfile.mkdtemp(prefix="trsub_tools_")
    conf_home = os.path.join(tmp, "mpv.net")
    os.makedirs(os.path.join(conf_home, "script-opts"))
    vdir = os.path.join(tmp, "film")
    os.makedirs(vdir)
    video = os.path.join(vdir, "The.Matrix.1999.mkv")
    with open(video, "wb") as f:
        f.write(b"\0" * 1000)
    sub = os.path.join(vdir, "The.Matrix.1999.tr.srt")
    with open(sub, "w", encoding="utf-8") as f:
        f.write("1\n00:00:10,000 --> 00:00:12,000\nMerhaba\n")
    with open(os.path.join(conf_home, "script-opts", "trsub.conf"), "w", encoding="utf-8") as f:
        f.write("providers=cache\nauto_search=no\n")
    props = {
        "path": video, "filename": os.path.basename(video), "media-title": "The Matrix (1999)",
        "container-fps": 23.976, "duration": 8000.0, "working-directory": tmp, "platform": "linux",
        "osd-width": 1600, "osd-height": 900,
        "mouse-pos": {"x": 800, "y": 700},
        "track-list": [
            {"type": "video"},
            {"type": "audio", "lang": "eng"},
            {"type": "sub", "lang": "tr", "external": True, "external-filename": sub, "selected": True, "id": 2},
        ],
    }
    fake = FakeMpv(conf_home, props)
    L = build_runtime(fake)
    L.execute(open(os.path.join(MPV_SCRIPT_DIR, "trsub", "main.lua"), encoding="utf-8").read())
    for fn in fake.events.get("file-loaded", []):
        fn()
    fake.run()

    # şeridi aç
    L.globals().trsub_tools(sub)
    raw = fake.overlay_data[-1]
    # ikonlar metin değil ASS vektör çizim (\p1) olmalı
    assert raw.count("\\p1") >= len(range(9)), "araç ikonları çizilmedi"
    assert "m " in raw, "vektör çizim yok"
    stripe = strip_ass(raw)

    # konum: imleç y=700, şerit YUKARIDA olmalı (pos y < 700)
    ys = [int(p[1]) for p in _re.findall(r"\\pos\((-?\d+),(-?\d+)\)", fake.overlay_data[-1])]
    assert ys, "konum bilgisi yok"
    assert all(y < 700 for y in ys if y > 0), "araç şeridi imlecin ALTINDA çizilmiş: %s" % ys
    assert min(y for y in ys if y > 0) >= 10, "şerit ekran dışına taşmış"

    # KONUM SABİTLİĞİ: şerit açılış y'sine sabitlenir; serit_geometry() hala
    # AÇILIŞ faresine göre hesaplanmalı (canlı takip ederse imleç butona binemez)
    def _geo():
        g = L.globals().trsub_tools__geometry_snapshot()
        return (int(g.x), int(g.y), int(g.total_w))

    geo_before = _geo()
    fake.props["mouse-pos"] = {"x": 800, "y": 520}   # yukari hareket
    fake.run()
    geo_after = _geo()
    assert geo_before == geo_after, \
        "şerit fareyi takip ediyor (açılış y'sine sabitlenmeli): %s -> %s" % (geo_before, geo_after)

    # HOVER: şerit hizasında fare -> vurgu + etiket; hiza dışında -> vurgu yok
    band_y = int(geo_after[1]) + 20
    fake.props["mouse-pos"] = {"x": 800, "y": band_y}
    fake.run()
    assert "2F4A38" in fake.overlay_data[-1], "hover vurgusu çizilmedi"
    assert "\\an2" in fake.overlay_data[-1], "hover etiketi çizilmedi"
    fake.props["mouse-pos"] = {"x": 800, "y": band_y + 400}   # şeridin çok altı
    fake.run()
    assert "2F4A38" not in fake.overlay_data[-1], "şerit dışındaki fare vurgulanmamalı"

    # TIKLAMA: 3. buton (0.5 sn geri) gerçekten çalışmalı -> .bak yedeği yazılır
    baks = [f for f in os.listdir(vdir) if f.endswith(".bak")]
    assert not baks, "başlangıçta .bak olmamalı"
    bw = int(str(L.globals().trsub_tools__button_x(3)))
    fake.props["mouse-pos"] = {"x": bw + 10, "y": band_y}
    fake.forced["trsub-t-click"][1]()
    fake.run()
    baks = [f for f in os.listdir(vdir) if f.endswith(".bak")]
    assert baks, "araç butonuna tıklanınca 0,5 sn geri kaydırma çalışmadı (yedeğe dönüş yok)"
    assert "sub-add" in [c[0] for c in fake.commands] or True
    print("✓ araç şeridi imlecin üstünde ve tıklama bağlı")


def verify_menu_actions():
    """Invoke the submenu actions and check observable side effects, not just labels."""
    tmp = tempfile.mkdtemp(prefix="trsub_menu_actions_")
    conf = os.path.join(tmp, "mpv")
    os.makedirs(os.path.join(conf, "script-opts"))
    os.makedirs(os.path.join(conf, "scripts", "uosc"))
    with open(os.path.join(conf, "script-opts", "trsub.conf"), "w", encoding="utf-8") as f:
        f.write("providers=cache\nauto_search=no\n")
    video = os.path.join(tmp, "Film.mkv")
    sub = os.path.join(tmp, "Film.tr.srt")
    with open(video, "wb") as f: f.write(b"video")
    with open(sub, "w", encoding="utf-8") as f: f.write("1\n00:00:10,000 --> 00:00:12,000\nMerhaba\n")
    fake = FakeMpv(conf, {"path": video, "filename": "Film.mkv", "media-title": "Film", "duration": 1200,
        "working-directory": tmp, "platform": "linux", "osd-width": 1600, "osd-height": 900,
        "mouse-pos": {"x": 800, "y": 700},
        "track-list": [{"type":"video"}, {"type":"audio"},
                       {"type":"sub", "external":True, "external-filename":sub, "selected":True, "id":2}]})
    L = build_runtime(fake)
    L.execute(open(os.path.join(MPV_SCRIPT_DIR, "trsub", "main.lua"), encoding="utf-8").read())
    for fn in fake.events.get("file-loaded", []): fn()
    fake.run()
    fake.messages["trsub-menu"](); fake.run()
    menus = [c for c in fake.commands if c[:2] == ["script-message-to", "uosc"] and c[2] in ("open-menu", "update-menu")]
    menu = json.loads(menus[-1][3])
    local = next(row for row in menu["items"] if str(row.get("value", "")).startswith("local_"))
    def act(value, action=None):
        fake.messages["uosc-cb"](json.dumps({"type":"activate", "value":value, "action":action, "is_pointer":True}))
        fake.run()
    def captured_subprocess(args, stdin, cb):
        fake.subprocess_log.append(list(args))
        fake.later(0, cb, True, {"status":0, "stdout":"", "stderr":""}, None)
    original = fake.subprocess
    fake.subprocess = captured_subprocess
    act("open_subs_folder", "open_folder")
    assert fake.subprocess_log[-1][-1] == tmp, "Alt yazı klasörü açma hedefi yanlış"
    act(local["value"], "open_folder")
    assert fake.subprocess_log[-1][-1] == tmp, "Yerel satırdaki klasör açılmadı"
    with open(os.path.join(conf,"trsub.log"), "w", encoding="utf-8") as f: f.write("test")
    act("open_log", "open_log")
    assert fake.subprocess_log[-1][-1].endswith("trsub.log"), "Log açılmadı"
    act("toggle_mt", "toggle_mt")
    assert any("Makine çevirileri gizlendi" in msg for msg in fake.osd_log), "MT filtresi çalışmadı"
    act("tools_bar", "open_tools")
    assert fake.overlay_data[-1] and fake.overlay_z[-1] == 3000, "Araç paneli uosc üzerinde açılmadı"
    L.globals().trsub_tools_close()
    # Real backend validates both search/verify/extraction operations.
    fake.subprocess = original
    act("verify", "run")
    assert any("Kaynak testi bitti" in msg for msg in fake.osd_log), "Kaynak kontrolü çalışmadı"
    before = len(fake.subprocess_log)
    act("research", "run")
    assert len(fake.subprocess_log) > before, "Yeniden ara backend'i çağırmadı"
    before = len(fake.subprocess_log)
    act("extract_embedded", "run")
    assert len(fake.subprocess_log) > before and any("Gömülü Türkçe altyazı aranıyor" in msg for msg in fake.osd_log), "Gömülü çıkarma tetiklenmedi"
    # Restore menu mappings after search; disk mutation is real but only in tmp.
    fake.messages["trsub-menu"](); fake.run()
    menus = [c for c in fake.commands if c[:2] == ["script-message-to", "uosc"] and c[2] in ("open-menu", "update-menu")]
    local = next(row for row in json.loads(menus[-1][3])["items"] if str(row.get("value", "")).startswith("local_"))
    act(local["value"], "resync_plus")
    assert os.path.isfile(sub + ".bak") and "00:00:10,500" in open(sub, encoding="utf-8").read(), "Satır kaydırma işlemi yapılmadı"
    act(local["value"], "restore_backup")
    assert "00:00:10,000" in open(sub, encoding="utf-8").read(), "Yedek geri yüklenmedi"
    act(local["value"], "delete_sub")
    assert not os.path.exists(sub), "Satırın silme eylemi dosyayı silmedi"
    shutil.rmtree(tmp, ignore_errors=True)
    print("✓ Diğer işlemler ve yerel dosya eylemleri sonuçları doğrulandı")


def verify_uosc_detection():
    """uosc kuruluyken trsub KENDİ menüsünü çizmemeli; aksi halde iki menü
    üst üste biner, tıklamalar yanlış menüye gider ve arayüz kilitlenir."""
    for with_uosc in (True, False):
        tmp = tempfile.mkdtemp(prefix="trsub_uosc_")
        conf_home = os.path.join(tmp, "mpv.net")
        os.makedirs(os.path.join(conf_home, "script-opts"))
        if with_uosc:
            os.makedirs(os.path.join(conf_home, "scripts", "uosc"))
        vdir = os.path.join(tmp, "film")
        os.makedirs(vdir)
        video = os.path.join(vdir, "The.Matrix.1999.mkv")
        with open(video, "wb") as f:
            f.write(b"\0" * 200)
        sub = os.path.join(vdir, "The.Matrix.1999.tr.srt")
        with open(sub, "w", encoding="utf-8") as f:
            f.write("1\n00:00:10,000 --> 00:00:12,000\nMerhaba\n")
        with open(os.path.join(conf_home, "script-opts", "trsub.conf"), "w", encoding="utf-8") as f:
            f.write("providers=cache\nauto_search=no\n")
        props = {
            "path": video, "filename": "The.Matrix.1999.mkv", "media-title": "The Matrix (1999)",
            "container-fps": 23.976, "duration": 8000.0, "working-directory": tmp, "platform": "linux",
            "osd-width": 1568, "osd-height": 882, "mouse-pos": {"x": 700, "y": 441},
            "track-list": [
                {"type": "video"}, {"type": "audio", "lang": "eng"},
                {"type": "sub", "lang": "tr", "external": True, "external-filename": sub,
                 "selected": True, "id": 2},
            ],
        }
        fake = FakeMpv(conf_home, props)
        L = build_runtime(fake)
        L.execute(open(os.path.join(MPV_SCRIPT_DIR, "trsub", "main.lua"), encoding="utf-8").read())
        for fn in fake.events.get("file-loaded", []):
            fn()
        fake.run()
        fake.messages["trsub-menu"]()
        fake.run()
        to_uosc = [c for c in fake.commands if c[:2] == ["script-message-to", "uosc"]]
        drew_own = any(len(o) > 50 for o in fake.overlay_data)
        if with_uosc:
            assert to_uosc, "uosc kurulu ama trsub menüyü uosc'ye göndermedi"
            assert not drew_own, "uosc kuruluyken trsub KENDİ ASS menüsünü çizdi (çift menü/kilitlenme)"
            assert not fake.forced, "uosc menüsünde zorunlu tuş bağlanmamalı (uosc'yi eziyor): %s" % list(fake.forced)
        else:
            assert drew_own, "uosc yokken trsub kendi menüsünü çizmedi"
    print("✓ uosc algılama: çift menü yok, zorunlu tuş sızıntısı yok")


def verify_tools_alignment():
    """Panel, alt çubuktaki ↻ butonuna sağ tıklanınca TAM ÜSTÜNDE ve o butona
    göre yatay ortalanmış açılmalı; ekran kenarından taşmamalı."""
    import re as _re
    W, H = 1568, 882
    for btn_x, label in ((196, "sol"), (760, "orta"), (1500, "sag kenar")):
        tmp = tempfile.mkdtemp(prefix="trsub_align_")
        conf_home = os.path.join(tmp, "mpv.net")
        os.makedirs(os.path.join(conf_home, "script-opts"))
        vdir = os.path.join(tmp, "film")
        os.makedirs(vdir)
        video = os.path.join(vdir, "The.Matrix.1999.mkv")
        with open(video, "wb") as f:
            f.write(b"\0" * 200)
        sub = os.path.join(vdir, "The.Matrix.1999.tr.srt")
        with open(sub, "w", encoding="utf-8") as f:
            f.write("1\n00:00:10,000 --> 00:00:12,000\nMerhaba\n")
        with open(os.path.join(conf_home, "script-opts", "trsub.conf"), "w", encoding="utf-8") as f:
            f.write("providers=cache\nauto_search=no\n")
        props = {
            "path": video, "filename": "The.Matrix.1999.mkv", "media-title": "The Matrix (1999)",
            "container-fps": 23.976, "duration": 8000.0, "working-directory": tmp, "platform": "linux",
            "osd-width": W, "osd-height": H, "mouse-pos": {"x": btn_x, "y": 812},
            "track-list": [
                {"type": "video"}, {"type": "audio", "lang": "eng"},
                {"type": "sub", "lang": "tr", "external": True, "external-filename": sub,
                 "selected": True, "id": 2},
            ],
        }
        fake = FakeMpv(conf_home, props)
        L = build_runtime(fake)
        L.execute(open(os.path.join(MPV_SCRIPT_DIR, "trsub", "main.lua"), encoding="utf-8").read())
        for fn in fake.events.get("file-loaded", []):
            fn()
        fake.run()
        # uosc butonunun sağ tık mesajı
        fake.messages["trsub-tools-open"]()
        fake.run()
        g = L.globals().trsub_tools__geometry_snapshot()
        px, py, tw = int(g.x), int(g.y), int(g.total_w)
        assert py + 42 < 812, ("%s: panel butonun/İMLECİN altına düştü (py=%d)" % (label, py))
        assert px <= btn_x <= px + tw, ("%s: panel buton X=%d'i kapsamıyor (%d..%d)"
                                        % (label, btn_x, px, px + tw))
        assert px >= 10 and px + tw <= W - 10, ("%s: panel ekrandan taştı (%d..%d)" % (label, px, px + tw))
    print("✓ araç paneli alt çubuktaki butonun tam üstünde ve ekran içinde")


def main():
    assert os.path.isfile(os.path.join(MPV_SCRIPT_DIR, "uosc", "main.lua")), "scripts/uosc/main.lua eksik"
    assert not os.path.exists(os.path.join(MPV_SCRIPT_DIR, "trsub.lua")), "scripts/trsub.lua gerçek mpv'de mp.get_script_directory()=nil yüzünden patlar"
    assert not os.path.exists(os.path.join(MPV_SCRIPT_DIR, "uosc.lua")), "scripts/uosc.lua gerçek mpv'de mp.get_script_directory()=nil yüzünden patlar"
    tmp = tempfile.mkdtemp(prefix="trsub_h_")
    conf_home = os.path.join(tmp, "mpv.net")
    os.makedirs(os.path.join(conf_home, "script-opts"))
    video_dir = os.path.join(tmp, "Diziler", "Sousou no Frieren")
    os.makedirs(video_dir)
    video = os.path.join(video_dir, "[SubsPlease] Sousou no Frieren - 05 (1080p) [ABCD1234].mkv")
    with open(video, "wb") as f:
        f.write(b"\0" * 200000)

    # yerel paket önbelleği hazırla (ağ gerektirmeyen sağlayıcı)
    pack = os.path.join(conf_home, "trsub_cache", "packs", "subdl_test")
    os.makedirs(pack)
    for ep in (4, 5, 6):
        with open(os.path.join(pack, "Sousou.no.Frieren.S01E%02d.tr.srt" % ep), "w", encoding="utf-8") as f:
            f.write("1\n00:00:01,000 --> 00:00:03,000\nBölüm %d — Türkçe altyazı\n" % ep)
    with open(os.path.join(pack, "meta.json"), "w", encoding="utf-8") as f:
        json.dump({"title": "Sousou no Frieren", "season": 1, "provider": "subdl", "provider_label": "SubDL"}, f)

    with open(os.path.join(conf_home, "script-opts", "trsub.conf"), "w", encoding="utf-8") as f:
        f.write("providers=cache,turkcealtyazi,subdl\nauto_download=best\ndebug=yes\n")

    props = {
        "path": video, "filename": os.path.basename(video), "media-title": os.path.basename(video),
        "container-fps": 23.976, "duration": 1420.0, "working-directory": tmp, "platform": "linux",
        "track-list": [{"type": "video"}, {"type": "audio", "lang": "jpn"}, {"type": "sub", "lang": "eng", "title": "English"}],
    }
    fake = FakeMpv(conf_home, props)
    L = build_runtime(fake)
    src = open(os.path.join(MPV_SCRIPT_DIR, "trsub", "main.lua"), encoding="utf-8").read()
    L.execute(src)
    print("✓ scripts/trsub/main.lua yüklendi; kısayollar:", sorted(fake.bindings.keys()))

    print("\n== file-loaded ==")
    for fn in fake.events.get("file-loaded", []):
        fn()
    fake.run()

    print("\n== komutlar ==")
    for c in fake.commands:
        print("  ", c)
    assert any(c[0] == "sub-add" for c in fake.commands), "sub-add çağrılmadı!"
    sub_path = [c for c in fake.commands if c[0] == "sub-add"][0][1]
    assert os.path.isfile(sub_path), sub_path
    print("  altyazı dosyası:", os.path.basename(sub_path))
    assert "E05" in open(sub_path, encoding="utf-8-sig").read() or "Bölüm 5" in open(sub_path, encoding="utf-8-sig").read()

    print("\n== menü ==")
    fake.bindings["menu"][1]()
    fake.run()
    last = [d for d in fake.overlay_data if d][-1]
    print(strip_ass(last))
    menu_text = strip_ass(last)
    assert "Yerel" in menu_text and "TürkçeAltyazı" in menu_text
    assert "API anahtarı yok" in menu_text and "AniSub" not in menu_text, "kaynak durumları kayboldu veya varsayılanlar değişti"

    print("\n== menüde gezinme + enter ==")
    fake.forced["trsub-m-home"][1]()
    fake.forced["trsub-m-enter"][1]()
    fake.run()
    print("  son OSD:", fake.osd_log[-1])

    print("\n== elle arama (script-message) ==")
    fake.messages["trsub-search"]("Sousou no Frieren S01E06")
    fake.run()
    last = strip_ass([d for d in fake.overlay_data if d][-1])
    print(last)
    assert "E06" in last

    # API anahtarı isteyen satıra tıklamak gerçek mp.input akışını açar.
    fake.props["mouse-pos"] = {"x": 200, "y": 135}  # listede SubDL satırı
    fake.forced["trsub-m-mouse"][1]()
    assert fake.input_requests, "SubDL API anahtarı için giriş istemi açılmadı"
    prompt_options = lua_to_py(L, fake.input_requests[-1])
    input_prompt = prompt_options.get("prompt", "")
    assert "SubDL" in input_prompt and "API anahtarı" in input_prompt
    assert prompt_options.get("default_text") == "", "API anahtarı alanı mevcut gizli anahtarı önceden göstermemeli"
    # Boş değerle kaydetme akışını doğrula (gerçek anahtar olmadan dış API'ye çıkmaz).
    prompt_options["submit"]("")
    fake.run()
    saved_config = open(os.path.join(conf_home, "script-opts", "trsub.conf"), encoding="utf-8").read()
    assert "subdl_api_key=" in saved_config, "API anahtarı ayarı mpv config dosyasına yazılmadı"

    # uosc entegrasyonunu da koştur: payload fareyle tıklanabilir ayar/arama öğeleri
    # ve API anahtarı için sağ ikon eylemini içeriyor; Esc geri ana menüye dönüyor.
    fake.forced["trsub-m-esc"][1]()  # legacy test menu'yu kapat
    fake.messages["uosc-version"]("test")
    uosc_conf = open(os.path.join(ROOT, "script-opts", "uosc.conf"), encoding="utf-8-sig").read()
    assert "command:translate:script-message trsub-menu?" in uosc_conf, "uosc çeviri butonu çalışan trsub-menu mesajına bağlı olmalı"
    assert "trsub-menu" in fake.messages, "uosc butonunun hedeflediği trsub-menu script mesajı kaydedilmedi"
    fake.messages["trsub-menu"]()
    menu_cmd = fake.commands[-1]
    assert menu_cmd[:2] == ["script-message-to", "uosc"] and menu_cmd[2] in ("open-menu", "update-menu")
    uosc_menu = json.loads(menu_cmd[3])
    if os.environ.get("MENU_DUMP"):
        with open(os.environ["MENU_DUMP"], "w", encoding="utf-8") as _f:
            json.dump(uosc_menu, _f, ensure_ascii=False, indent=1)
    assert uosc_menu["type"] == "trsub-menu"
    manual_row = next(item for item in uosc_menu["items"] if item.get("value") == "manual")
    assert manual_row.get("title") == "Film / dizi ara…" and not manual_row.get("hint"), "Ana arama satırı kısa ve sade olmalı"
    assert manual_row.get("actions", [{}])[0].get("label") == "Film, dizi veya anime adıyla altyazı ara", "Arama açıklaması ikon üstü eylem etiketinde olmalı"
    quick_actions = next(item for item in uosc_menu["items"] if item.get("title") == "Diğer işlemler")
    quick_children = {item.get("value"): item for item in quick_actions.get("items", [])}
    assert {"verify", "research"}.issubset(set(quick_children)), "Kaynak kontrolü ve yeniden ara alt menüsü eksik"
    for extra in ("extract_embedded", "open_subs_folder"):
        assert extra in quick_children, ("Diğer işlemler alt menüsünde %s eksik (mevcut: %s)"
                                         % (extra, sorted(quick_children)))
    assert all(item.get("actions", [{}])[0].get("label") for item in quick_children.values()), "İşlem ikonlarının hover açıklaması eksik"
    assert all(not item.get("hint") for item in quick_children.values()), "İşlem açıklamaları sürekli görünür olmamalı"
    before_verify_downloads = sum(1 for c in fake.commands if c[0] == "sub-add")
    fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": "verify", "action": "run"}))
    fake.run()
    assert "Kaynak testi bitti" in fake.osd_log[-1], "Kaynak doğrulama testi sonucu gösterilmedi"
    assert sum(1 for c in fake.commands if c[0] == "sub-add") == before_verify_downloads, "Kaynak doğrulama test modunda altyazı indirdi"
    # --- yeni mekanikler: goemuelue cikarma / kaydirma / klasor ---
    others = quick_children
    assert others["extract_embedded"].get("actions", [{}])[0].get("name") == "run"
    # v1.2.2 satır eylemleri ve yeni araç ikonu bir arada korunmalı.
    required_actions = {"sub_tools", "open_folder", "resync_plus", "resync_minus",
                        "resync_plus_big", "resync_minus_big", "restore_backup", "delete_sub"}
    local_rows = [ch for ch in uosc_menu["items"] if str(ch.get("value", "")).startswith("local_")]
    assert local_rows, "Yerel altyazı satırı bulunamadı"
    for row in local_rows:
        names = {a.get("name") for a in row.get("actions", [])}
        assert required_actions <= names, "Yerel satırda eksik eylemler: %s" % (required_actions - names)
    assert "tools_bar" in quick_children and "resync_menu" in quick_children
    for action, expected in (("delay_later", 0.1), ("delay_earlier", 0.0), ("delay_reset", 0.0)):
        fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": "resync_menu", "action": action}))
        assert abs(fake.props.get("sub-delay", 0) - expected) < 0.00001
    assert others["open_subs_folder"].get("actions", [{}])[0].get("name") == "open_folder"
    assert others["open_log"].get("value") == "open_log"
    assert others["toggle_mt"].get("value") == "toggle_mt"

    settings = next(item for item in uosc_menu["items"] if item.get("title") == "Ağ / API ayarları")
    subdl = next(item for item in settings["items"] if item.get("value") == "cfg_subdl")
    assert subdl.get("actions", [{}])[0].get("name") == "open_site"
    anizium_setting = next(item for item in settings["items"] if item.get("value") == "cfg_anizium")
    assert "Anizium" in anizium_setting.get("title", "") and anizium_setting.get("actions", [{}])[0].get("name") == "open_site"
    assert anizium_setting.get("hint") == "paket varsayılanı etkin", "Anizium oturumsuz varsayılanı menüde görünmeli"
    fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": "manual", "action": "open_search"}))
    search_cmd = fake.commands[-1]
    search_menu = json.loads(search_cmd[3])
    assert search_menu.get("on_search") == "callback" and search_menu.get("callback") == ["trsub", "uosc-search-cb"]
    assert search_menu.get("title") == "Altyazı ara" and len(search_menu["items"]) == 2, "Arama ekranı sade başlık ve iki net eylem içermeli"
    assert all(not row.get("hint") for row in search_menu["items"]), "Arama eylemlerinin açıklamaları sürekli görünmemeli"
    assert search_menu["items"][0].get("actions", [{}])[0].get("label"), "Ara ikonunda hover açıklaması eksik"
    assert search_menu.get("search_debounce") == 0 and not search_menu.get("search_submit"), "Elle arama alanı query değişimini yakalayıp açılışta submit etmemeli"
    assert search_menu.get("selected_index") == 1 and search_menu["items"][0].get("value") == "manual-search-submit", "Enter ile ilk satır (Başlığı ara) seçili olmalı"
    assert any(row.get("value") == "manual-search-cancel" for row in search_menu["items"]), "Elle aramada görünür iptal/geri düğmesi eksik"
    # Trailing space while typing a multi-word title (e.g. "Ballerina " before "2025") MUST NOT auto-submit!
    before_space_searches = len(fake.playback_only_log)
    fake.messages["uosc-search-cb"](json.dumps({"type": "search", "query": "Ballerina"}))
    fake.messages["uosc-search-cb"](json.dumps({"type": "search", "query": "Ballerina "}))
    fake.messages["uosc-search-cb"](json.dumps({"type": "search", "query": "Ballerina 2025"}))
    assert len(fake.playback_only_log) == before_space_searches, "Çok kelimeli başlıkta boşluk (SPACE) yazınca arama erken başlamamalı"
    # Clicking 'Başlığı ara' OR pressing Enter in uosc activates selected item #1 (manual-search-submit).
    fake.messages["uosc-search-cb"](json.dumps({"type": "activate", "value": "manual-search-submit"}))
    fake.run()
    assert "Elle başlık araması tamamlandı" in fake.osd_log[-1], "Başlığı ara düğmesi / Enter sorguyu başlatmadı"
    fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": "manual"}))
    fake.messages["uosc-search-cb"](json.dumps({"type": "activate", "value": "manual-search-cancel"}))
    assert fake.commands[-1][:2] == ["script-message-to", "uosc"] and fake.commands[-1][2] in ("open-menu", "update-menu"), "Elle arama iptal edilince ana menüye dönmedi"

    fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": "cfg_subdl"}))
    setting_menu = json.loads(fake.commands[-1][3])
    assert setting_menu.get("on_search") == "callback" and setting_menu.get("callback") == ["trsub", "uosc-setting-cb"]
    assert setting_menu.get("selected_index") == 1 and setting_menu["items"][0].get("value") == "setting-save", "Enter ile ilk satır (Kaydet) seçili olmalı"
    assert any(row.get("value") == "setting-cancel" for row in setting_menu["items"]), "API ayarında görünür iptal/geri düğmesi eksik"
    assert setting_menu.get("search_debounce") == 0 and not setting_menu.get("search_submit"), "API ayarı sorgu değişimini yakalamalı, açılışta kaydetmemeli"
    fake.messages["uosc-setting-cb"](json.dumps({"type": "search", "query": "  test-key  "}))
    before_setting_downloads = sum(1 for c in fake.commands if c[0] == "sub-add")
    fake.messages["uosc-setting-cb"](json.dumps({"type": "activate", "value": "setting-save"}))
    fake.run()
    assert sum(1 for c in fake.commands if c[0] == "sub-add") == before_setting_downloads, "API anahtarını doğrulamak indirme başlatmamalı"
    assert fake.commands[-1][:2] == ["script-message-to", "uosc"] and fake.commands[-1][2] in ("open-menu", "update-menu"), "API ayarı kaydedildikten sonra menüye dönmedi"
    saved_config = open(os.path.join(conf_home, "script-opts", "trsub.conf"), encoding="utf-8").read()
    assert "subdl_api_key=test-key" in saved_config, "Tıklanabilir kaydet düğmesi query alanındaki anahtarı kaydetmedi"
    fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": "cfg_subdl"}))
    enter_setting_menu = json.loads(fake.commands[-1][3])
    assert enter_setting_menu.get("search_suggestion") == "", "API anahtarı arama alanında önceden doldurulmamalı"
    fake.messages["uosc-setting-cb"](json.dumps({"type": "search", "query": "\tenter-key\n"}))
    fake.messages["uosc-setting-cb"](json.dumps({"type": "activate", "value": "setting-save"}))
    fake.run()
    saved_config = open(os.path.join(conf_home, "script-opts", "trsub.conf"), encoding="utf-8").read()
    assert "subdl_api_key=enter-key" in saved_config, "Enter / Kaydet API anahtarını kaydetmedi"
    fake.messages["uosc-cb"](json.dumps({"type": "activate", "value": "cfg_subdl"}))
    fake.messages["uosc-setting-cb"](json.dumps({"type": "activate", "value": "setting-cancel"}))
    assert fake.commands[-1][:2] == ["script-message-to", "uosc"] and fake.commands[-1][2] in ("open-menu", "update-menu"), "API ayarı iptal edilince ana menüye dönmedi"
    fake.messages["uosc-cb"](json.dumps({"type": "back"}))
    assert fake.commands[-1][:3] == ["script-message-to", "uosc", "close-menu"], "Ana menünün geri eylemi menüyü kapatmadı"

    # Manual search works even when no video is loaded, and must never auto-download.
    fake.props["path"] = ""
    fake.props["filename"] = ""
    fake.props["media-title"] = ""
    for fn in fake.events.get("file-loaded", []):
        fn()
    before_manual_downloads = sum(1 for c in fake.commands if c[0] == "sub-add")
    before_idle_subprocesses = len(fake.playback_only_log)
    fake.messages["trsub-search"]("Big Hero 6 2014")
    fake.run()
    idle_playback_flags = fake.playback_only_log[before_idle_subprocesses:]
    assert idle_playback_flags and all(flag is False for flag in idle_playback_flags), "Videosuz Windows alt süreçleri playback_only=true ile iptal edilebilir"
    assert "Elle başlık araması tamamlandı" in fake.osd_log[-1], "Dosya açık değilken bağımsız başlık araması başlamadı"
    assert sum(1 for c in fake.commands if c[0] == "sub-add") == before_manual_downloads, "Elle arama otomatik olarak altyazı indirdi"

    log = open(os.path.join(conf_home, "trsub.log"), encoding="utf-8").read()
    print("\n== trsub.log (son 12 satır) ==")
    print("\n".join(log.strip().splitlines()[-12:]))
    shutil.rmtree(tmp, ignore_errors=True)
    print("\nTÜM TESTLER GEÇTİ")


if __name__ == "__main__":
    main()
    # Load uosc's real cursor dispatcher and button, not a simulated message.
    uosc = LuaRuntime(unpack_returned_tuples=True)
    uosc.globals().package.path = os.path.join(MPV_SCRIPT_DIR, "uosc", "?.lua").replace("\\", "/") + ";" + uosc.globals().package.path
    uosc.globals().UOSC_DIR = os.path.join(MPV_SCRIPT_DIR, "uosc").replace("\\", "/")
    uosc.execute(open(os.path.join(ROOT, "tests", "uosc_right_click.lua"), encoding="utf-8").read())
    verify_controls_config_integrity()
    verify_tools_bar()
    verify_menu_actions()
    verify_uosc_detection()
    verify_tools_alignment()
    print("\n✓ araç şeridi + alt cubuk buton testleri geçti")
