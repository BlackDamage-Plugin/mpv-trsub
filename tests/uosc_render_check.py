#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""uosc'yi GERCEKTEN calistirip alt cubuk butonlarinin CIZILDIGINI olcer.

Neden bu test var:
  v1.2.6'ya kadar alt cubuktaki trsub (↻) butonu hic gorunmuyordu. Sebep:
  uosc'nin ana render dongusu `local result = element:render()` deyip yalnizca
  DONEN ass nesnesini ekrana basar. TrsubToolsButton:render() bir sey
  dondurmedigi icin buton hic cizilmiyordu - ne ikon ne tiklanabilir alan.

  Bu test uosc'yi (gercek main.lua + gercek Controls/Button/TrsubToolsButton)
  sahte bir mpv ortaminda ayaga kaldirir, controls= satirini gercek uosc.conf
  ile parse eder, toolbar elemanini bulur ve render() cagrisinin gercekten
  ASS ciktisi urettigini dogrular.
"""
import json, os, sys, tempfile
try:
    from lupa.luajit21 import LuaRuntime
except Exception:
    from lupa import LuaRuntime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
try:
    from lupa.luajit21 import LuaRuntime as LH
except Exception:
    pass

UOSC = os.path.join(ROOT, "scripts", "uosc")

L = LuaRuntime(unpack_returned_tuples=True)
G = L.globals()
LOG = []
OVERLAYS = []

# ---- fake assdraw ----
L.execute(r'''
assdraw = {}
local ass_mt = {}
ass_mt.__index = ass_mt
function ass_mt:new_event() self.events = self.events + 1; self.text = self.text .. string.format("\nDialogue: %d,", self.events) end
function ass_mt:merge(o) self.text = self.text .. (o and o.text or "") end
function ass_mt:append(s) self.text = self.text .. s end
function ass_mt:pos(x,y) end
function ass_mt:move(x,y) end
function ass_mt:rect(ax,ay,bx,by,o) self.text = self.text .. string.format("RECT %d %d %d %d;", ax,ay,bx,by) end
function ass_mt:round_rect_cw(ax,ay,bx,by,r) self.text = self.text .. string.format("RR %d %d %d %d;", ax,ay,bx,by) end
function ass_mt:round_rect_ccw(ax,ay,bx,by,r) self.text = self.text .. "RRCW;" end
function ass_mt:clip() end
function ass_mt:scale() self.scale = 1 return self end
function ass_mt:draw_start(s) self.text = self.text .. "DRAW{" end
function ass_mt:draw_stop() self.text = self.text .. "}" end
function ass_mt:draw_rect(ax,ay,bx,by) self.text = self.text .. string.format("DR %d %d %d %d;", ax,ay,bx,by) end
function assdraw.ass_new()
  local o = setmetatable({text = "", events = 0, scale = 1, width = 0, height = 0}, ass_mt)
  -- ass.lua metatable'i gercek assdraw.ass_new() uzerinden aliyor
  return o
end
''')

def mp_table(**k): return L.table(**k)

props = {
    "display-width": 1280, "display-height": 720,
    "osd-width": 1280, "osd-height": 720,
    "path": "/tmp/x/film.mkv", "filename": "film.mkv", "media-title": "Film (2020)",
    "duration": 7200.0, "time-pos": 100.0, "pause": False, "idle-active": False,
    "container-fps": 24.0, "estimated-display-fps": 60.0, "display-fps": 60.0,
    "fullscreen": False, "border": True, "current-vo": "gpu", "video-format": "h264",
    "track-list": [
        {"type": "video", "id": 1}, {"type": "audio", "id": 2, "lang": "eng"},
        {"type": "sub", "id": 3, "lang": "tr", "external": True},
    ],
    "chapter-list": [], "editions": [], "speed": 1.0, "volume": 100.0,
    "mouse-pos": {"x": 640, "y": 700},
    "vid": 1, "aid": 2, "sid": 3, "video-params": {"w": 1920, "h": 1080},
}
observers = {}

def get_property(name, default=None):
    v = props.get(name, default)
    if isinstance(v, bool): return "yes" if v else "no"
    return v
def get_property_native(name, default=None):
    return props.get(name, default)
def get_property_bool(name, default=False):
    v = props.get(name, default)
    return bool(v) if not isinstance(v, str) else v == "yes"
def observe_property(name, kind, fn):
    observers.setdefault(name, []).append(fn)
def commandv(*a): LOG.append(("commandv", list(a)))
def command(s): LOG.append(("command", s))
def set_property(n, v): props[n] = v
def set_property_native(n, v): props[n] = v
def set_property_bool(n, v): props[n] = v
def register_event(n, fn): return None
def register_script_message(n, fn): LOG.append(("msg-reg", n))
def add_key_binding(*a, **k): return None
def add_forced_key_binding(*a, **k): return None
def remove_key_binding(*a): return None
def unobserve_property(*a): return None
def unregister_event(*a): return None
def set_key_bindings(*a): return None
def abort_async_command(*a): return None
def format_time(t): return "00:00:00"
def get_time(): return 0.0
def get_osd_size(): return (1280, 720, 1.0)
def osd_message(*a, **k): pass
def command_native(t):
    if t and t[0] == "expand-path":
        p = t[1]
        if p.startswith("~~/"): return os.path.join(HOME, p[3:])
        return p
    return None
def command_native_async(*a): return 0

class Timer:
    def __init__(self, delay, fn, periodic=False):
        self.fn, self.delay, self.periodic, self.enabled = fn, delay, periodic, True
    def kill(self): self.enabled = False
    def resume(self): self.enabled = True
    def is_enabled(self): return self.enabled
def add_timeout(delay, fn): return Timer(delay, fn)
def add_periodic_timer(delay, fn): return Timer(delay, fn, True)

HOME = tempfile.mkdtemp(prefix="uoscsim_")
os.makedirs(os.path.join(HOME, "script-opts"), exist_ok=True)
# GERCEK uosc.conf'u kopyala
import shutil
shutil.copy(os.path.join(ROOT, "script-opts", "uosc.conf"), os.path.join(HOME, "script-opts", "uosc.conf"))

msg = L.table(info=lambda *a: None, warn=lambda *a: None, error=lambda *a: LOG.append(("ERROR", " ".join(str(x) for x in a))),
              verbose=lambda *a: None, debug=lambda *a: None, fatal=lambda *a: LOG.append(("FATAL", " ".join(str(x) for x in a))))

def _read_options(o, name=None, *rest):
    path = os.path.join(HOME, "script-opts", str(name) + ".conf")
    if not os.path.isfile(path): return
    for line in open(path, encoding="utf-8-sig"):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line: continue
        k, v = line.split("=", 1); k, v = k.strip(), v.strip()
        try:
            cur = o[k]
        except Exception:
            continue
        if isinstance(cur, bool): o[k] = v.lower() in ("yes", "true", "1")
        elif isinstance(cur, (int, float)):
            try: o[k] = float(v)
            except Exception: pass
        else: o[k] = v
options = L.table(read_options=_read_options)
utils = L.table(join_path=lambda a, b: os.path.join(a, b),
                read_file=lambda p: open(p, encoding="utf-8").read() if os.path.isfile(p) else None,
                write_file=lambda p, c: open(p, "w", encoding="utf-8").write(c) or True,
                get_env_list=lambda *a: [],
                split_path=lambda p: (os.path.dirname(p) + "/", os.path.basename(p)),
                parse_json=lambda s, *a: None, format_json=lambda t: "{}",
                file_info=lambda p: None,
                subprocess=lambda *a, **k: None,
                subprocess_detached=lambda *a, **k: None,
                subprocess_jsAsync=lambda *a, **k: None,
                toast=lambda *a, **k: None)

def create_osd_overlay(fmt):
    ov = L.table(data="", res_x=1280, res_y=720, z=1000)
    def update(self_=None):
        OVERLAYS.append(ov.data)
    def remove(self_=None): OVERLAYS.append(None)
    ov.update = update
    ov.remove = remove
    return ov

mp = L.table(
    get_property=get_property, get_property_native=get_property_native, get_property_bool=get_property_bool,
    set_property=set_property, set_property_native=set_property_native, set_property_bool=set_property_bool,
    observe_property=observe_property, unobserve_property=unobserve_property,
    commandv=commandv, command=command, command_native=command_native, command_native_async=command_native_async,
    register_event=register_event, unregister_event=unregister_event,
    register_script_message=register_script_message,
    add_key_binding=add_key_binding, add_forced_key_binding=add_forced_key_binding,
    remove_key_binding=remove_key_binding, set_key_bindings=set_key_bindings,
    add_timeout=add_timeout, add_periodic_timer=add_periodic_timer,
    create_osd_overlay=create_osd_overlay, get_osd_size=get_osd_size,
    osd_message=osd_message, format_time=format_time, get_time=get_time,
    abort_async_command=abort_async_command,
    get_script_directory=lambda: os.path.join(ROOT, "scripts", "uosc"),
    get_wakeup_time=lambda: 0,
)

reg = L.eval("function(name, mod) package.preload[name] = function() return mod end end")
reg("mp", mp); reg("mp.utils", utils); reg("mp.msg", msg); reg("mp.options", options)
reg("mp.assdraw", L.table(ass_new=G.assdraw["ass_new"] if False else None))
# mp.assdraw = assdraw fonksiyonlari
L.execute("package.preload['mp.assdraw'] = function() return assdraw end")
L.execute("package.preload['mp.assdraw'] = function() return assdraw end")
G.mp = mp

uosc_lua = UOSC.replace("\\", "/")
home_lua = HOME.replace("\\", "/")
L.execute('package.path = "%s/?.lua;%s/?/init.lua;" .. package.path' % (uosc_lua, uosc_lua))
L.execute('HOME = "%s"' % home_lua)

try:
    L.execute(open(os.path.join(UOSC, "main.lua"), encoding="utf-8").read())
except Exception as e:
    print("uosc main.lua YUKLENEMEDI:"); print(e); sys.exit(2)

els = G.Elements
controls = G.Elements["controls"]
print("controls elemani:", controls is not None)
if controls is None:
    print("HATA: controls olusmadi"); sys.exit(2)

disp = G.display
DW,DH = int(os.environ.get("DW","1568")), int(os.environ.get("DH","882"))
disp["width"]=DW; disp["height"]=DH; disp["ax"]=0; disp["ay"]=0; disp["bx"]=DW; disp["by"]=DH; disp["initialized"]=True
props["osd-width"]=DW; props["osd-height"]=DH

# elemanlari olceklendir
L.execute("""
state.is_video = true
state.is_audio = false
state.has_image = false
state.is_idle = false
state.has_many_audio = true
state.has_many_video = false
state.has_many_edition = false
state.is_stream = false
Elements:trigger('dispositions')
Elements:trigger('display')
""")
# ---------------- DOGRULAMALAR ----------------
layout_items = [c for c in controls.layout.values()]
kinds = [c["kind"] for c in layout_items]
print("yerlesimdeki kontrol sayisi:", len(layout_items))

# 1) trsub butonu yerlesimde OLMALI
assert "toolbar" in kinds, (
    "trsub (↻) butonu alt cubuk yerlesiminde YOK! controls= satirinda "
    "'trsub-sync' bozulmus olabilir (virgul/parametre hatasi)."
)

# 2) onceki surumlerde VAR OLAN butonlarin hepsi yerinde olmali
required = {"menu": "menu", "subtitles": "subtitles", "command": "translate"}
icons_present = {c["element"].icon for c in layout_items if c["element"] is not None}
for need in ("menu", "subtitles", "translate", "arrow_back_ios", "arrow_forward_ios",
             "aspect_ratio", "crop", "fit_screen", "crop_free"):
    assert need in icons_present, "alt cubuktan kaybolan buton: %s (mevcut: %s)" % (need, sorted(icons_present))

# 3) trsub butonu: bul, kutusu gecerli mi, GERCEKTEN ciziliyor mu?
toolbar = None
for c in controls.controls.values():
    if c["kind"] == "toolbar":
        toolbar = c["element"]
assert toolbar is not None, "toolbar elemani hic olusmamis"
assert toolbar.icon == "sync", "trsub butonunun ikonu 'sync' degil: %r" % (toolbar.icon,)
assert toolbar.enabled, "trsub butonu enabled=False (tiklanamaz)"
assert (toolbar.bx - toolbar.ax) > 0 and (toolbar.by - toolbar.ay) > 0, \
    "trsub butonunun kutusu sifir: %s" % ((toolbar.ax, toolbar.ay, toolbar.bx, toolbar.by),)

# gorunurluk: fare uzerine gelince gorunur olmali
L.eval("function(t) t.min_visibility = 1 end")(toolbar)
vis = L.eval("function(t) return t:get_visibility() end")(toolbar)
assert vis > 0, "trsub butonu gorunmuyor (visibility=%s)" % (vis,)

# EN KRITIK TEST: render() ass DONDURMELI.
# uosc `local result = element:render(); if result then ass:merge(result) end`
# yapiyor; nil donerse buton hic cizilmez (v1.2.6 ve oncesi).
out = L.eval("function(t) return t:render() end")(toolbar)
assert out is not None, (
    "TrsubToolsButton:render() nil donduruyor -> uosc bu butonu HIC CIZMEZ. "
    "Button.render(self) sonucunu return etmelisin."
)
text = out["text"] if hasattr(out, "keys") else ""
assert text and len(text) > 20, "trsub butonu icin ASS ciktisi bos: %r" % (text,)
assert "sync" in text, "trsub ikonu cizime yazilmamis: %r" % (text[:200],)
assert "\\pos(" in text, "cizimde konum yok: %r" % (text[:200],)
# buton konumu ekran icinde olmali
assert 0 <= toolbar.ax < toolbar.bx <= DW, "buton yatayda ekran disi: %s" % ((toolbar.ax, toolbar.bx),)
assert 0 <= toolbar.ay < toolbar.by <= DH, "buton dikeyde ekran disi: %s" % ((toolbar.ay, toolbar.by),)

print("  trsub butonu: icon=%s kutu=(%d,%d,%d,%d)" % (
    toolbar.icon, toolbar.ax, toolbar.ay, toolbar.bx, toolbar.by))
print("  render() -> %d karakterlik ASS cizimi (ikon + konum dogru)" % len(text))
print("\n\u2713 uosc GERCEKTEN calisti: trsub butonu ciziliyor ve butun butonlar yerinde")

# Sayisal ozet: ekranda kac buton var
print("  ekrandaki butonlar:", " ".join(sorted(i for i in icons_present if i)))

# ---------------- TIKLAMA DOGRULAMASI ----------------
# Kullanici "butona basilmiyor" dedigi icin: sol tik ve sag tik gercekten
# script-message gonderiyor mu? uosc'nin zone mekanizmasini taklit ediyoruz.
LOG.clear()
toolbar.on_click()
L.execute("-- kuyruktaki timeout'lari calistir")
sent = [l for l in LOG if l[0] == "commandv"]
click_msgs = [c[1] for c in sent if len(c[1]) >= 3 and c[1][0] == "script-message-to"]
assert any("trsub-sync-toggle" in m[2] for m in click_msgs), \
    "SOL TIK trsub'a 'trsub-sync-toggle' gondermiyor: %s" % (click_msgs,)
print("  sol tik ->", [m for m in click_msgs if "trsub-sync-toggle" in m[2]])

LOG.clear()
toolbar.on_right_click()
sent = [l for l in LOG if l[0] == "commandv"]
right_msgs = [c[1] for c in sent if len(c[1]) >= 3 and c[1][0] == "script-message-to"]
assert any("trsub-tools-open" in m[2] for m in right_msgs), \
    "SAG TIK trsub'a 'trsub-tools-open' gondermiyor: %s" % (right_msgs,)
print("  sag tik ->", [m for m in right_msgs if "trsub-tools-open" in m[2]])

# Ceviri butonu (translate) dogru script-message'i gonderiyor mu?
tr = None
for c in controls.controls.values():
    el = c["element"]
    if el is not None and getattr(el, "icon", None) == "translate":
        tr = el
assert tr is not None, "ceviri (translate) butonu bulunamadi"
LOG.clear()
tr.on_click()
sent = [l for l in LOG if l[0] in ("commandv", "command")]
assert any("trsub-menu" in str(s) for s in sent), \
    "CEVIRI butonu 'trsub-menu' gondermiyor (tiklaninca cevap vermez): %s" % (sent,)
print("  ceviri butonu ->", [s for s in sent if "trsub-menu" in str(s)])

print("\n\u2713 butonlar tiklamaya cevap veriyor (sol/sag tik + ceviri)")
