--[[
trsub — mpv / mpv.net için otomatik Türkçe altyazı bulucu
===========================================================
Dosya açıldığında etkin Türkçe altyazı kaynaklarını (AltyaziDB, TürkçeAltyazı,
OpenSubtitles, SubDL, SubSource, SubtitleCat + yerel paket önbelleği) paralel
tarar, sonuçları siteye göre gruplanmış bir menüde listeler; Enter ile indirir, videonun
yanına <dosya>.tr.srt olarak kaydeder ve anında yükler.

Kısayollar (trsub.conf'tan değiştirilebilir):
  Ctrl+t        menüyü aç/kapat (arama yapılmadıysa başlatır)
  Ctrl+Shift+t  yeniden ara
  Ctrl+Alt+t    en iyi sonucu indir ve yükle
Menü içinde: ↑/↓ seç · Enter indir · o sayfayı tarayıcıda aç · a en iyisini indir
             r yeniden ara · / elle başlık yaz · Esc kapat

Gereksinim: Python 3.7+ (python.org — kurulumda "Add to PATH" işaretle). pip gerekmez.
RAR arşivleri için 7-Zip veya WinRAR (Windows 10/11'de yerleşik tar da çoğu RAR'ı açar).
]]

local mp = require "mp"
local utils = require "mp.utils"
local msg = require "mp.msg"
local options = require "mp.options"

local o = {
    -- davranış
    auto_search = true,            -- dosya açılınca otomatik ara
    auto_download = "best",        -- best: en iyi sonucu otomatik indir | ask: menüyü aç | off: sadece bildir
    auto_min_score = 45,           -- otomatik indirme için en düşük puan (0-100+)
    skip_if_tr_exists = true,      -- gömülü/harici Türkçe altyazı zaten varsa arama yapma
    min_duration = 300,            -- bu saniyeden kısa videolarda otomatik arama yapma (fragman/klip)
    close_menu_after_download = true,
    -- siteler (virgülle; sıra = menü sırası)
    providers = "cache,altyazidb,thesubtitledb,opensubtitles,turkcealtyazi,yifysubtitles,gestdown,anizium,subdl,subsource,subtitlecat,subf2m,tvsubtitles,animekalesi",
    machine_translations = true,   -- makine çevirilerini de listele (SubtitleCat, SubDL AI)
    max_results_per_provider = 15,
    -- API anahtarları / oturumlar
    subdl_api_key = "",            -- https://subdl.com/panel/api
    subsource_api_key = "",        -- kişisel anahtar: https://subsource.net/api-docs
    altyazidb_api_key = "",         -- resmî API: altyazidb.com/profil → API anahtarı
    opensubtitles_api_key = "",    -- https://www.opensubtitles.com/consumers
    opensubtitles_username = "",
    opensubtitles_password = "",
    anizium_session = "",          -- x.anizium.co user-session (yalnızca anime altyazı)
    anizium_profile = "",
    -- ağ
    proxy = "",                    -- örn. http://127.0.0.1:8080 (HTTP proxy)
    dns_over_https = "cloudflare", -- cloudflare / google / off; işletim sistemi DNS'ine dokunmadan DoH
    http_timeout = 15,
    search_timeout = 45,           -- tüm arama için üst sınır (saniye)
    sync_timeout = 360,            -- altyazı eşitleme üst sınırı (saniye; büyük 4K dosyalar için trsub.conf'tan değiştirilebilir)
    -- kayıt
    save_next_to_video = true,     -- false ise ~~/trsub_cache/subs/ altına kaydeder
    resync_step = 0.5,             -- altyazı kaydırma adımı (saniye); Shift+ok ile 5 sn
    probe_embedded_subs = true,    -- videoda gömülü TR altyazı var mı bak (ffprobe)
    -- python
    python_path = "",              -- boş: otomatik bul (python / py -3 / python3). Konsol penceresi açılıyorsa: pythonw
    ffmpeg_path = "",              -- boş: otomatik bul (PATH + mpv klasörü). Gömülü altyazı çıkarma için
    -- görünüm
    font_size = 20,
    max_rows = 14,
    -- kısayollar
    key_menu = "ctrl+t",
    key_research = "ctrl+T",
    key_best = "ctrl+alt+t",
    key_sync = "alt+s",
    key_sync_undo = "alt+z",
    key_mark = "alt+b",
    sponsorblock_categories = "intro,sponsor,outro",
    auto_next_episode = "no",
    debug = false,
}
options.read_options(o, "trsub")

-- ---------------------------------------------------------------------------
-- yardımcılar
-- ---------------------------------------------------------------------------
local function is_windows()
    local p = mp.get_property_native("platform")
    if p then return p == "windows" end
    return package.config:sub(1, 1) == "\\"
end
local function is_macos()
    local p = mp.get_property_native("platform")
    if p then return p == "darwin" end
    return (os.getenv("HOME") or ""):match("^/Users/") ~= nil
end

local function script_dir()
    -- When loaded through scripts/trsub.lua, mp.get_script_directory() points
    -- at scripts/, but this implementation and backend live under scripts/trsub/.
    local src = debug.getinfo(1, "S").source:sub(2)
    local from_source = src:match("^(.*)[/\\][^/\\]+$")
    if from_source and from_source ~= "" then return from_source end
    local d = mp.get_script_directory()
    if d and d ~= "" then return d end
    return "."
end

local SCRIPT_DIR = script_dir()
local BACKEND = utils.join_path(utils.join_path(SCRIPT_DIR, "backend"), "trsub.py")
local CONF_HOME = mp.command_native({ "expand-path", "~~home/" })
local CACHE_DIR = utils.join_path(CONF_HOME, "trsub_cache")
local LOG_PATH = utils.join_path(CONF_HOME, "trsub.log")

-- Log dosyası 2 MB'ı geçince bir defaya mahsus döndür (trsub.log → trsub.log.1)
local LOG_ROTATED = false
local function rotate_log_if_needed()
    if LOG_ROTATED then return end
    LOG_ROTATED = true
    local info = utils.file_info and utils.file_info(LOG_PATH)
    if not info or (info.size or 0) < 2 * 1024 * 1024 then return end
    local old = LOG_PATH .. ".1"
    os.remove(old)
    os.rename(LOG_PATH, old)
end

local function log(...)
    rotate_log_if_needed()
    local parts = {}
    for i = 1, select("#", ...) do parts[#parts + 1] = tostring(select(i, ...)) end
    local line = table.concat(parts, " ")
    msg.info(line)
    local f = io.open(LOG_PATH, "a")
    if f then
        f:write(os.date("%Y-%m-%d %H:%M:%S"), " ", line, "\n")
        f:close()
    end
end
local function dbg(...)
    if o.debug then log("[debug]", ...) end
end

local function split(s, sep)
    local out = {}
    for part in tostring(s or ""):gmatch("[^" .. (sep or ",") .. "]+") do
        local p = part:gsub("^%s+", ""):gsub("%s+$", "")
        if p ~= "" then out[#out + 1] = p end
    end
    return out
end

local function osd(text, dur)
    mp.osd_message("trsub: " .. text, dur or 4)
end

local function ass_escape(s)
    s = tostring(s or "")
    s = s:gsub("\\", "/"):gsub("{", "(" ):gsub("}", ")"):gsub("\n", " ")
    return s
end

local function trunc(s, n)
    s = tostring(s or "")
    -- UTF-8 güvenli kısaltma
    local count, i = 0, 1
    while i <= #s do
        local c = s:byte(i)
        local len = (c >= 240 and 4) or (c >= 224 and 3) or (c >= 192 and 2) or 1
        count = count + 1
        if count > n then return s:sub(1, i - 1) .. "…" end
        i = i + len
    end
    return s
end

-- ---------------------------------------------------------------------------
-- durum
-- ---------------------------------------------------------------------------
local SCRIPT_NAME = (mp.get_script_name and mp.get_script_name()) or "trsub"
-- uosc kurulu mu? Yalnızca klasör varlığına GÜVENME: portatif kurulumda mpv
-- --config-dir ile başka yerden çalışır ve ~~home farklı olabilir. Bu yüzden
-- uosc'un kendi duyurusunu (script-message uosc-version) da dinliyoruz.
-- KRİTİK: bayrak yanlışlıkla false kalırsa trsub kendi ASS menüsünü çizer,
-- uosc de gerçek menüsünü çizer → iki menü üst üste biner, tıklamalar
-- yanlış menüye gider ve arayüz kilitlenir.
local UOSC_ACTIVE = false
if utils.file_info then
    local uosc_dir = utils.join_path(utils.join_path(CONF_HOME, "scripts"), "uosc")
    local uosc_own = utils.join_path(utils.join_path(SCRIPT_DIR, "uosc"), "main.lua")
    if utils.file_info(uosc_dir) or utils.file_info(uosc_own) then UOSC_ACTIVE = true end
end
mp.register_script_message("uosc-version", function(ver)
    if not UOSC_ACTIVE then
        UOSC_ACTIVE = true
        -- menü açıksa kendi ASS çizimini bırak, uosc'ye devret
        if S and S.menu_open then
            pcall(function() ov:remove() end)
            pcall(function() unbind_menu_keys() end)
            S.menu_open = false
            pcall(function() open_menu() end)
        end
    end
    dbg("uosc algılandı: v" .. tostring(ver))
end)


local S = {
    gen = 0,            -- her dosya için artar; eski geri çağrıları yok saymak için
    media = nil,
    query = nil,
    display = "",
    results = {},       -- provider -> yanıt
    pending = {},       -- provider -> true (aranıyor)
    running = 0,
    searched = false,
    handles = {},
    menu_open = false,
    sel = 1,
    sel_provider = nil,
    rows = {},
    click_lines = {},
    uosc_items = {},
    uosc_locals = {},
    uosc_providers = {},
    uosc_prompt = nil,
    downloaded_files = {},
    downloading = false,
    notice = nil,
    verify_only = false,
    manual_search_only = false,
    last_title_override = nil,
    timeout_timer = nil,
    syncing = false,
    sync_handle = nil,
    sync_gen = 0,
    sync_state = nil,
    sys_report = nil,    -- son sistem kontrolu sonucu (cmd=diagnose)
    sys_running = false,
    marks = {},          -- sahne isaretleri (cmd=bookmarks)
    marks_running = false,
    sync_stage = nil,    -- "hazırlanıyor" | "eşitleniyor" | "bitti" | "hata"
    sync_started = nil,  -- eşitlemenin başladığı an (mp.get_time)
    sync_audio_label = nil,  -- seçili ses izi (dil + sıra)
    sync_last = nil,     -- son eşitleme sonucu (panelde gösterilir)
    history_list = {},   -- izleme geçmişi (cmd=history)
    history_total = 0,
    history_running = false,
    favorites = {},
}
local PY = nil
local LABELS = {
    cache = "Yerel paket önbelleği", altyazidb = "AltyaziDB", altyazidb_api = "AltyaziDB (resmî API)",
    thesubtitledb = "The Subtitle DB",
    turkcealtyazi = "TürkçeAltyazı",
    yifysubtitles = "YIFY Subtitles", gestdown = "Gestdown (Addic7ed)", anizium = "Anizium",
    subdl = "SubDL", subsource = "SubSource (deneysel)", opensubtitles = "OpenSubtitles", subtitlecat = "SubtitleCat",
    subf2m = "SubF2M", tvsubtitles = "TVsubtitles.net", animekalesi = "AnimeKalesi",
}

local ACTIVE_PROVIDERS = {
    cache = true, altyazidb = true, altyazidb_api = true, thesubtitledb = true, opensubtitles = true, turkcealtyazi = true,
    yifysubtitles = true, gestdown = true, anizium = true,
    subdl = true, subsource = true, subtitlecat = true,
    subf2m = true, tvsubtitles = true, animekalesi = true,
}
local DEFAULT_PROVIDERS = { "cache", "altyazidb", "altyazidb_api", "thesubtitledb", "opensubtitles", "turkcealtyazi", "yifysubtitles", "gestdown", "anizium", "subdl", "subsource", "subtitlecat", "subf2m", "tvsubtitles", "animekalesi" }
local function enabled_providers()
    local out, seen = {}, {}
    for _, name in ipairs(split(o.providers, ",")) do
        name = tostring(name):lower()
        if ACTIVE_PROVIDERS[name] and not seen[name] then
            seen[name] = true
            out[#out + 1] = name
        end
    end
    -- Eski kullanıcı ayarlarında kapatılan site adları kalmış olabilir; boş listeye düşürme.
    return #out > 0 and out or DEFAULT_PROVIDERS
end

local function backend_config()
    return {
        subdl_api_key = o.subdl_api_key,
        subsource_api_key = o.subsource_api_key,
        altyazidb_api_key = o.altyazidb_api_key,
        opensubtitles_api_key = o.opensubtitles_api_key,
        opensubtitles_username = o.opensubtitles_username,
        opensubtitles_password = o.opensubtitles_password,
        anizium_session = o.anizium_session,
        anizium_profile = o.anizium_profile,
        proxy = o.proxy,
        dns_over_https = o.dns_over_https,
        http_timeout = o.http_timeout,
        machine_translations = o.machine_translations and "yes" or "no",
        max_results_per_provider = o.max_results_per_provider,
        save_next_to_video = o.save_next_to_video and "yes" or "no",
        ffmpeg_path = o.ffmpeg_path,
        debug = o.debug and "yes" or "no",
    }
end

-- ---------------------------------------------------------------------------
-- python bulma / backend çalıştırma
-- ---------------------------------------------------------------------------
local function py_candidates()
    if o.python_path ~= "" then return { split(o.python_path, " ") } end
    if is_windows() then
        return { { "python" }, { "py", "-3" }, { "python3" }, { "pythonw" } }
    end
    return { { "python3" }, { "python" } }
end

local function detect_python(cb)
    if PY then return cb(true) end
    local cands = py_candidates()
    local i = 0
    local function try_next()
        i = i + 1
        local c = cands[i]
        if not c then
            log("Python bulunamadı. python.org'dan Python 3 kur ve kurulumda 'Add python.exe to PATH' seçeneğini işaretle.")
            return cb(false)
        end
        local args = {}
        for _, a in ipairs(c) do args[#args + 1] = a end
        args[#args + 1] = "-c"
        args[#args + 1] = "import sys;print(sys.version_info[0]*100+sys.version_info[1])"
        mp.command_native_async({
            name = "subprocess", args = args, capture_stdout = true, capture_stderr = true, playback_only = false,
        }, function(ok, res)
            local ver = ok and res and res.status == 0 and tonumber(((res.stdout or ""):match("%d+")) or 0) or 0
            if ver >= 307 then
                PY = c
                log("Python bulundu: " .. table.concat(c, " ") .. " (" .. ver .. ")")
                cb(true)
            else
                dbg("python adayı başarısız:", table.concat(c, " "), res and res.status, res and res.stderr)
                try_next()
            end
        end)
    end
    try_next()
end

local REQ_SEQ = 0
local function write_req_file(json)
    REQ_SEQ = REQ_SEQ + 1
    local dir = os.getenv("TEMP") or os.getenv("TMP") or CONF_HOME or "/tmp"
    local sep = is_windows() and "\\" or "/"
    dir = dir:gsub("[/\\]+$", "")
    local path = string.format("%s%strsub_req_%d_%d_%d.json", dir, sep, os.time(), math.floor(mp.get_time() * 1000) % 100000, REQ_SEQ)
    local f = io.open(path, "wb")
    if not f then return nil end
    f:write(json)
    f:close()
    return path
end

local function run_backend(req, cb, playback_only)
    local args = {}
    for _, a in ipairs(PY) do args[#args + 1] = a end
    args[#args + 1] = BACKEND
    req.config = backend_config()
    req.cache_dir = CACHE_DIR
    local json = utils.format_json(req)
    if not json then return cb(nil, "istek JSON'a çevrilemedi") end
    local req_file = write_req_file(json)
    local cmd = {
        name = "subprocess", args = args, capture_stdout = true, capture_stderr = true,
        playback_only = playback_only or false,
    }
    if req_file then
        args[#args + 1] = req_file
    else
        cmd.stdin_data = json
    end
    return mp.command_native_async(cmd, function(ok, res, err)
        if req_file then pcall(os.remove, req_file) end
        if not ok or not res then return cb(nil, err or "subprocess başlatılamadı") end
        if res.stderr and res.stderr ~= "" then log("[backend " .. (req.provider or req.cmd) .. "] " .. res.stderr:gsub("%s+$", "")) end
        if res.killed_by_us then return cb(nil, "iptal edildi") end
        local data = utils.parse_json(res.stdout or "")
        if type(data) ~= "table" then
            return cb(nil, "backend yanıtı okunamadı (çıkış " .. tostring(res.status) .. ") — trsub.log'a bak")
        end
        if data.ok == false and not data.status then data.status = "error" end
        cb(data)
    end)
end

local function get_input_module()
    local ok, input = pcall(require, "mp.input")
    if not ok or not input or not input.get then
        osd("Ayar girişi için mpv 0.38+ gerekir; script-opts/trsub.conf dosyasını düzenle", 7)
        return nil
    end
    return input
end

function save_setting(name, value, label, no_research)
    local config_path = utils.join_path(utils.join_path(CONF_HOME, "script-opts"), "trsub.conf")
    run_backend({ cmd = "set_option", option = name, value = value, config_path = config_path }, function(data, err)
        if not data or not data.ok then
            osd("Ayar kaydedilemedi: " .. trunc((data and data.error) or err or "bilinmeyen hata", 100), 7)
            return
        end
        o[name] = value
        S.notice = label .. " kaydedildi. Kaynaklar yeniden deneniyor…"
        log("ayar güncellendi: " .. name)
        osd(S.notice, 4)
        if not no_research and _G.trsub_start_search then
            _G.trsub_start_search(true, S.last_title_override, true)
        end
    end, false)
end
_G.trsub_save_option = function(name, value)
    save_setting(name, value, name, true)   -- aramayı tetikleme: sadece ayarı yaz
end

local function validate_and_save(name, value, label)
    if value == nil then return end
    if name == "dns_over_https" then
        value = tostring(value):gsub("^%s+", ""):gsub("%s+$", ""):lower()
        if value ~= "cloudflare" and value ~= "google" and value ~= "off" then
            osd("DNS seçeneği cloudflare, google veya off olmalı", 5)
            return
        end
    elseif name:match("_api_key$") or name == "anizium_session" or name == "anizium_profile" then
        value = tostring(value):gsub("^%s+", ""):gsub("%s+$", "")
    elseif name == "proxy" then
        value = tostring(value):gsub("^%s+", ""):gsub("%s+$", "")
        if value ~= "" and not value:lower():match("^https?://") then
            osd("Proxy adresi http:// veya https:// ile başlamalı", 5)
            return
        end
    end
    save_setting(name, value, label)
end

local function prompt_setting(name, prompt, label)
    if UOSC_ACTIVE then
        S.uosc_prompt = { name = name, label = label }
        local menu = {
            type = "trsub-setting",
            title = prompt,
            footnote = "Yaz/yapıştır · ‘Kaydet ve kaynakları doğrula’ya tıkla veya Enter’a bas · Esc: iptal",
            search_style = "palette",
            search_suggestion = "",
            search_debounce = 0,
            selected_index = 1,
            on_search = "callback",
            callback = { SCRIPT_NAME, "uosc-setting-cb" },
            items = {
                {
                    title = "Kaydet ve kaynakları doğrula",
                    hint = "Tıkla veya Enter · girilen anahtar ekranda düz metin görünür",
                    icon = "save",
                    value = "setting-save",
                    keep_open = true,
                },
                {
                    title = "İptal — ayarı kaydetmeden geri dön",
                    hint = "Tıkla veya Esc",
                    icon = "arrow_back",
                    value = "setting-cancel",
                },
                {
                    title = "Değeri yukarıdaki alana yapıştır veya yaz",
                    hint = "Ardından ‘Kaydet ve kaynakları doğrula’yı tıkla",
                    icon = "info_outline",
                    muted = true,
                    selectable = false,
                },
            },
        }
        S.uosc_prompt.query = ""
        local json = utils.format_json(menu)
        if json then
            S.menu_open = false
            mp.commandv("script-message-to", "uosc", "open-menu", json)
        end
        return
    end
    local input = get_input_module()
    if not input then return end
    input.get({
        prompt = prompt .. " (Enter: kaydet, Esc: vazgeç): ",
        default_text = (name:match("_api_key$") or name == "anizium_session") and "" or tostring(o[name] or ""),
        submit = function(value)
            input.terminate()
            validate_and_save(name, value, label)
        end,
    })
end

local PROVIDER_SITES = {
    altyazidb = "https://altyazidb.online",
    altyazidb_api = "https://altyazidb.com",
    thesubtitledb = "https://thesubtitledb.org",
    opensubtitles = "https://www.opensubtitles.com",
    turkcealtyazi = "https://turkcealtyazi.org",
    yifysubtitles = "https://yifysubtitles.ch",
    gestdown = "https://www.addic7ed.com",
    anizium = "https://x.anizium.co",
    subdl = "https://subdl.com/panel/api",
    subsource = "https://subsource.net/api-docs",
    subtitlecat = "https://www.subtitlecat.com",
    subf2m = "https://subf2m.co",
    tvsubtitles = "https://www.tvsubtitles.net",
    animekalesi = "https://animekalesi.com",
}

local function provider_action(provider, result)
    local label = LABELS[provider] or provider
    local reason = tostring((result and (result.error or result.note)) or "sonuç bulunamadı")
    local low = reason:lower()
    if provider == "subdl" and (not tostring(o.subdl_api_key or ""):match("%S") or low:find("api anahtarı", 1, true)) then
        prompt_setting("subdl_api_key", "SubDL ücretsiz API anahtarı (subdl.com/panel/api)", "SubDL API anahtarı")
    elseif provider == "altyazidb_api" and (not tostring(o.altyazidb_api_key or ""):match("%S") or low:find("anahtar", 1, true)) then
        prompt_setting("altyazidb_api_key", "AltyaziDB resmî API anahtarı (altyazidb.com → üye ol → profil → API)", "AltyaziDB API anahtarı")
    elseif provider == "subsource" and (not tostring(o.subsource_api_key or ""):match("%S") or low:find("api anahtarı", 1, true)) then
        prompt_setting("subsource_api_key", "SubSource kişisel API anahtarı (subsource.net/api-docs)", "SubSource API anahtarı")
    elseif provider == "anizium" and (low:find("oturum", 1, true) or low:find("401", 1, true)) then
        prompt_setting("anizium_session", "Anizium özel user-session (paket varsayılanı reddedildiyse)", "Anizium oturumu")
    elseif provider == "opensubtitles" and (not tostring(o.opensubtitles_api_key or ""):match("%S") or low:find("401", 1, true) or low:find("api anahtarı", 1, true)) then
        prompt_setting("opensubtitles_api_key", "OpenSubtitles API anahtarı (opsiyonel — boşsa v3 anahtarsız)", "OpenSubtitles API anahtarı")
    elseif low:find("dns", 1, true) or low:find("name or service", 1, true) then
        prompt_setting("dns_over_https", "DNS-over-HTTPS: cloudflare / google / off", "DNS-over-HTTPS ayarı")
    else
        osd(label .. ": " .. trunc(reason, 110) .. " · d: DNS · p: proxy · h/v: API", 8)
    end
end

_G.trsub_config_subdl = function() prompt_setting("subdl_api_key", "SubDL ücretsiz API anahtarı", "SubDL API anahtarı") end
_G.trsub_config_altyazidb_api = function() prompt_setting("altyazidb_api_key", "AltyaziDB resmî API anahtarı (altyazidb.com → profil → API)", "AltyaziDB API anahtarı") end
_G.trsub_config_subsource = function() prompt_setting("subsource_api_key", "SubSource kişisel API anahtarı (subsource.net/api-docs)", "SubSource API anahtarı") end
_G.trsub_config_anizium = function() prompt_setting("anizium_session", "Anizium özel user-session (paket varsayılanı reddedildiyse)", "Anizium oturumu") end
_G.trsub_config_opensubtitles = function() prompt_setting("opensubtitles_api_key", "OpenSubtitles API anahtarı (ücretsiz)", "OpenSubtitles API anahtarı") end
_G.trsub_config_dns = function() prompt_setting("dns_over_https", "DNS-over-HTTPS: cloudflare / google / off", "DNS-over-HTTPS ayarı") end
_G.trsub_config_proxy = function() prompt_setting("proxy", "HTTP proxy URL (boş bırakıp Enter ile kaldır)", "HTTP proxy") end

local function open_url(url)
    if not url or url == "" then return end
    local args
    if is_windows() then
        args = { "rundll32", "url.dll,FileProtocolHandler", url }
    elseif is_macos() then
        args = { "open", url }
    else
        args = { "xdg-open", url }
    end
    mp.command_native_async({ name = "subprocess", args = args, playback_only = false, detach = true }, function() end)
    osd("Tarayıcıda açılıyor…", 2)
end

function open_folder(path)
    if not path or path == "" then return end
    local dir = path
    -- dosya verildiyse klasörünü al
    if (dir:match("%.[%w]+$")) then
        local d = utils.split_path(dir)
        if d and d ~= "" then dir = d end
    end
    dir = dir:gsub("[/\\]+$", "")
    if dir == "" then return end
    if is_windows() then
        mp.command_native_async({ name = "subprocess", args = { "explorer.exe", dir },
                                  playback_only = false, detach = true }, function() end)
        osd("📂 Klasör açılıyor: " .. trunc(dir, 60), 3)
        return
    end
    if is_macos() then
        mp.command_native_async({ name = "subprocess", args = { "open", dir }, playback_only = false, detach = true }, function() end)
    else
        mp.command_native_async({ name = "subprocess", args = { "xdg-open", dir }, playback_only = false, detach = true }, function() end)
    end
    osd("📂 Klasör açılıyor: " .. trunc(dir, 60), 3)
end
_G.trsub_open_folder = open_folder

-- ---------------------------------------------------------------------------
-- medya bilgisi
-- ---------------------------------------------------------------------------
local function collect_media()
    local path = mp.get_property("path") or ""
    local filename = mp.get_property("filename") or ""
    local is_url = path:match("^%a[%w+.%-]*://") ~= nil
    local dir = ""
    local abs = path
    if not is_url and path ~= "" then
        if not (path:match("^%a:[/\\]") or path:match("^[/\\]")) then
            abs = utils.join_path(mp.get_property("working-directory") or "", path)
        end
        dir = utils.split_path(abs)
        dir = dir:gsub("[/\\]+$", "")
        if dir == "" then dir = "." end
    end
    return {
        path = abs, filename = filename, dir = dir, is_url = is_url,
        title = mp.get_property("media-title") or "",
        fps = mp.get_property_native("container-fps"),
        duration = mp.get_property_native("duration"),
    }
end

local all_items, render, close_menu
local resync_active, restore_backup, open_folder, resync_subtitle, load_sub
local open_tools, tools_hit_test, close_tools

local function norm_path(p)
    p = tostring(p or ""):gsub("\\", "/")
    if is_windows() then p = p:lower() end
    return p
end

local function path_basename(p)
    local _, fn = utils.split_path(tostring(p or ""))
    return (fn and fn ~= "") and fn or tostring(p or "")
end

local function is_sub_ext(fn)
    local low = tostring(fn or ""):lower()
    return low:match("%.srt$") or low:match("%.ass$") or low:match("%.ssa$") or low:match("%.vtt$") or low:match("%.sub$")
end

local function local_tr_subs()
    local out = {}
    local seen = {}
    local active_paths = {}
    for _, t in ipairs(mp.get_property_native("track-list") or {}) do
        if t.type == "sub" and t.external and t["external-filename"] then
            local np = norm_path(t["external-filename"])
            if t.selected then active_paths[np] = true end
        end
    end

    local function add(p)
        if not p or p == "" then return end
        local np = norm_path(p)
        if seen[np] then return end
        if utils.file_info and not utils.file_info(p) then return end
        seen[np] = true
        out[#out + 1] = { path = p, name = path_basename(p), active = active_paths[np] == true }
    end

    -- 1) Bu oturumda indirilenler
    for _, p in ipairs(S.downloaded_files or {}) do add(p) end

    -- 2) Oynatıcıda yüklü harici trsub / .tr. altyazıları
    for _, t in ipairs(mp.get_property_native("track-list") or {}) do
        if t.type == "sub" and t.external and t["external-filename"] then
            local fn = path_basename(t["external-filename"]):lower()
            local ti = (t.title or ""):lower()
            if ti:find("[trsub]", 1, true) or fn:find("%.tr%.") then
                add(t["external-filename"])
            end
        end
    end

    -- 3) Video klasöründeki <video_adı>.tr*.srt/.ass dosyaları
    local m = S.media
    if m and not m.is_url and m.dir and m.dir ~= "" and m.filename and m.filename ~= "" and utils.readdir then
        local base = m.filename:gsub("%.[^%.]+$", "")
        local base_low = base:lower()
        local files = utils.readdir(m.dir, "files") or {}
        table.sort(files)
        for _, fn in ipairs(files) do
            local low = fn:lower()
            if is_sub_ext(low) and low:sub(1, #base_low + 3) == (base_low .. ".tr") then
                local nxt = low:sub(#base_low + 4, #base_low + 4)
                if nxt == "." then
                    add(utils.join_path(m.dir, fn))
                end
            end
        end
    end
    return out
end

-- Aynı dosya zaten yüklüyse yeniden sub-add etmek yerine onu seçer.
function load_sub(path, title, lang)
    if not path or path == "" then return false end
    local np = norm_path(path)
    for _, t in ipairs(mp.get_property_native("track-list") or {}) do
        if t.type == "sub" and t.external and t["external-filename"]
            and norm_path(t["external-filename"]) == np then
            pcall(mp.set_property_number, "sid", t.id)
            return true, false
        end
    end
    mp.commandv("sub-add", path, "select", title or ("[trsub] " .. trunc(path_basename(path), 40)), lang or "tr")
    return true, true
end

local function select_local_sub(path)
    if not path or path == "" then return end
    local np = norm_path(path)
    for _, t in ipairs(mp.get_property_native("track-list") or {}) do
        if t.type == "sub" and t.external and t["external-filename"] and norm_path(t["external-filename"]) == np then
            mp.set_property_number("sid", t.id)
            osd("✓ Altyazı seçildi: " .. trunc(path_basename(path), 48), 3)
            if o.close_menu_after_download then close_menu() else render() end
            return
        end
    end
    load_sub(path, "[trsub] " .. trunc(path_basename(path), 40), "tr")
    osd("✓ Altyazı yüklendi: " .. trunc(path_basename(path), 48), 3)
    if o.close_menu_after_download then close_menu() else render() end
end

local function delete_subtitle_file(path, it)
    if not path or path == "" then return end
    local np = norm_path(path)
    -- 1) Oynatıcıda yüklüyse izi kaldır
    for _, t in ipairs(mp.get_property_native("track-list") or {}) do
        if t.type == "sub" and t.external and t["external-filename"] and norm_path(t["external-filename"]) == np then
            pcall(mp.commandv, "sub-remove", tostring(t.id))
        end
    end
    -- 2) Diskten sil
    local ok, err = os.remove(path)
    if not ok then
        log("silinemedi: " .. path .. " (" .. tostring(err) .. ")")
        osd("Altyazı silinemedi: " .. trunc(tostring(err or path_basename(path)), 60), 5)
        return
    end
    -- 3) Durumu temizle
    if it then
        it.downloaded = false
        it.downloaded_path = nil
    end
    for _, x in ipairs(all_items()) do
        if x.downloaded_path and norm_path(x.downloaded_path) == np then
            x.downloaded = false
            x.downloaded_path = nil
        end
    end
    local kept = {}
    for _, p in ipairs(S.downloaded_files or {}) do
        if norm_path(p) ~= np then kept[#kept + 1] = p end
    end
    S.downloaded_files = kept
    log("silindi: " .. path)
    osd("🗑 Altyazı silindi: " .. trunc(path_basename(path), 48), 4)
    render()
end

function resync_subtitle(path, delta)
    if not path or path == "" then return end
    if S.resyncing then osd("Zaten bir kaydırma sürüyor…", 2) return end
    S.resyncing = true
    run_backend({ cmd = "resync", path = path, delta = delta }, function(data, err)
        S.resyncing = false
        if not data or not data.ok then
            osd("Kaydırma başarısız: " .. trunc((data and data.error) or err or "?", 90), 6)
            return
        end
        local sign = delta >= 0 and "+" or ""
        log(string.format("kaydırıldı: %s %s%.2fs (%d satır)", path, sign, delta, data.shifted or 0))
        -- mpv dosyayı yeniden okusun: izi kaldır + tekrar ekle
        local np = norm_path(path)
        for _, t in ipairs(mp.get_property_native("track-list") or {}) do
            if t.type == "sub" and t.external and t["external-filename"] and norm_path(t["external-filename"]) == np then
                pcall(mp.commandv, "sub-remove", tostring(t.id))
            end
        end
        load_sub(path, "[trsub] " .. trunc(path_basename(path), 40), "tr")
        osd(string.format("⏱ Kaydırıldı %s%.2f sn · %d satır", sign, delta, data.shifted or 0), 4)
        render()
    end, false)
end

local function active_sub_path()
    -- seçili harici altyazı, yoksa son indirilen
    for _, t in ipairs(mp.get_property_native("track-list") or {}) do
        if t.type == "sub" and t.external and t.selected and t["external-filename"] then
            return t["external-filename"]
        end
    end
    local dl = S.downloaded_files or {}
    return dl[#dl]
end

local function extract_embedded_sub()
    local m = S.media or collect_media()
    if not m or not m.path or m.is_url then
        osd("Gömülü altyazı çıkarmak için yerel video dosyası açık olmalı", 5)
        return
    end
    osd("Gömülü Türkçe altyazı aranıyor… (ffmpeg)", 4)
    run_backend({ cmd = "extract_subs", path = m.path, media = m }, function(data, err)
        if not data or not data.ok then
            osd("Çıkarılamadı: " .. trunc((data and data.error) or err or "?", 110), 8)
            return
        end
        load_sub(data.path, "[trsub] gömülü Türkçe altyazı", "tr")
        S.downloaded_files[#S.downloaded_files + 1] = data.path
        osd("✓ Gömülü Türkçe altyazı çıkarıldı ve yüklendi: " .. trunc(path_basename(data.path), 50), 6)
        log("gömülü altyazı çıkarıldı: " .. tostring(data.path))
        if S.menu_open then render() end
    end, false)
end
_G.trsub_extract_embedded = extract_embedded_sub


_G.trsub_resync = function(delta) resync_subtitle(active_sub_path(), delta) end
_G.trsub_resync_active = resync_active

local function has_tr_sub()
    for _, t in ipairs(mp.get_property_native("track-list") or {}) do
        if t.type == "sub" then
            local l = (t.lang or ""):lower()
            local ti = (t.title or ""):lower()
            if l == "tr" or l == "tur" or l == "turkish" or ti:find("ürkçe", 1, true) or ti:find("urkce", 1, true)
                or ti:find("turkish", 1, true) or ti:find("[trsub]", 1, true) then
                return true
            end
        end
    end
    return false
end

-- ---------------------------------------------------------------------------
-- sonuçlar
-- ---------------------------------------------------------------------------
all_items = function()
    local out = {}
    for _, p in ipairs(enabled_providers()) do
        local r = S.results[p]
        if r and r.results then
            for _, it in ipairs(r.results) do out[#out + 1] = it end
        end
    end
    return out
end

local function best_item()
    local best, count = nil, 0
    for _, it in ipairs(all_items()) do
        count = count + 1
        if not it.browser_only and (not best or (it.score or 0) > (best.score or 0)) then best = it end
    end
    return best, count
end

local function item_line(it)
    local flags = {}
    if it.pack then flags[#flags + 1] = "PAKET" end
    if it.hi then flags[#flags + 1] = "HI" end
    if it.machine then flags[#flags + 1] = "MT" end
    if it.hash_match then flags[#flags + 1] = "HASH" end
    if it.browser_only then flags[#flags + 1] = "TARAYICI" end
    if it.downloaded then flags[#flags + 1] = "✓" end
    local s = trunc(it.release or it.title or "?", 64)
    if it.author and it.author ~= "" then s = s .. "  (" .. trunc(it.author, 18) .. ")" end
    if it.fps then s = s .. "  " .. tostring(it.fps) .. "fps" end
    if it.season or it.episode then
        s = s .. string.format("  S%02dE%02d", tonumber(it.season) or 0, tonumber(it.episode) or 0)
    end
    if #flags > 0 then s = s .. "  [" .. table.concat(flags, ",") .. "]" end
    if it.note and it.note ~= "" then s = s .. "  · " .. trunc(it.note, 30) end
    return s
end

-- ---------------------------------------------------------------------------
-- menü (ASS overlay)
-- ---------------------------------------------------------------------------
local ov = mp.create_osd_overlay("ass-events")

-- ---------------------------------------------------------------------------
-- Altyazı araçları: imlecin ÜSTÜNDE açılan yüzen şerit
-- (alt menü değil; menüyü kapatmadan, üstte belirir)
-- ---------------------------------------------------------------------------
local tov = mp.create_osd_overlay("ass-events")

local function build_rows()
    local rows = {}
    for _, p in ipairs(enabled_providers()) do
        local r = S.results[p]
        local label = LABELS[p] or p
        if r then
            label = r.label or label
            local items = r.results or {}
            local head = string.format("%s (%d)", label, r.total or #items)
            if r.status == "error" then
                head = head .. "  ✗ " .. trunc(r.error or "hata", 70)
            elseif r.status == "skipped" then
                head = head .. "  – " .. trunc(r.note or "atlandı", 70)
            elseif #items == 0 then
                head = head .. "  – sonuç yok"
            end
            local actionable = r.status == "error" or r.status == "skipped" or #items == 0
            rows[#rows + 1] = {
                kind = actionable and "action" or "header", text = head, status = r.status,
                empty = (#items == 0), provider = p, result = r,
            }
            for _, it in ipairs(items) do rows[#rows + 1] = { kind = "item", item = it } end
        elseif S.pending[p] then
            rows[#rows + 1] = { kind = "header", text = label .. "  … aranıyor", status = "pending", empty = true }
        end
    end
    return rows
end

local function selectable_indices()
    local idx = {}
    for i, r in ipairs(S.rows) do
        if r.kind == "item" or r.kind == "action" then idx[#idx + 1] = i end
    end
    return idx
end

local function remember_selection(i)
    S.sel = i
    local row = S.rows[i]
    S.sel_item = row and row.kind == "item" and row.item or nil
    S.sel_provider = row and row.kind == "action" and row.provider or nil
end

local function clamp_sel()
    local idx = selectable_indices()
    if #idx == 0 then S.sel = 0 S.sel_item = nil S.sel_provider = nil return end
    if S.sel_provider then
        for _, i in ipairs(idx) do
            if S.rows[i].kind == "action" and S.rows[i].provider == S.sel_provider then S.sel = i return end
        end
    end
    if S.sel_item then
        for _, i in ipairs(idx) do
            if S.rows[i].kind == "item" and S.rows[i].item == S.sel_item then S.sel = i return end
        end
    end
    if S.rows[S.sel] and (S.rows[S.sel].kind == "item" or S.rows[S.sel].kind == "action") then
        remember_selection(S.sel)
        return
    end
    for _, i in ipairs(idx) do
        if i >= S.sel then remember_selection(i) return end
    end
    remember_selection(idx[#idx])
end

-- ---------------------------------------------------------------------------
-- uosc yerel tıklanabilir menü (renkli başlık/buton + alt satırda dosya adı)
-- ---------------------------------------------------------------------------
-- ASS BGR renk kodları (&HBBGGRR&)
local PROV_COLORS = {
    cache = "70E890",
    altyazidb = "40B8FF",
    opensubtitles = "FFBA55",
    turkcealtyazi = "6B7BFF",
    subdl = "D8E248",
    subsource = "60C8FF",
    subtitlecat = "B0B0C0",
}

local function uosc_escape(s)
    s = tostring(s or "")
    s = s:gsub("\\", "\\\\"):gsub("{", "\\{"):gsub("}", "\\}"):gsub("[\r\n]+", " ")
    return s
end

local function uosc_item_subline(it)
    local parts = {}
    local fn = it.filename
    if (not fn or fn == "") and type(it.releases) == "table" and it.releases[1] and it.releases[1] ~= "" then
        fn = it.releases[1]
    end
    local rel = it.release or ""
    if fn and fn ~= "" and fn ~= rel then
        parts[#parts + 1] = trunc(fn, 62)
    elseif #rel > 52 then
        parts[#parts + 1] = trunc(rel, 68)
    else
        local ext = it.pack and ".zip/.rar (paket)" or ".srt"
        local base = (S.media and S.media.filename) and S.media.filename:gsub("%.[^%.]+$", "") or (it.title or "altyazi")
        parts[#parts + 1] = trunc(base, 44) .. ".tr" .. ext
    end
    if it.note and it.note ~= "" then
        parts[#parts + 1] = trunc(it.note, 26)
    end
    return table.concat(parts, "  ·  ")
end

-- Eşleşme uyumu: puanın YANINA okunur bir açıklama koyar.
-- Amaç: "82p" tek başına bir şey anlatmıyor. Kullanıcı "bu benim bölümüm mü,
-- aynı sürüm mü, yoksa sadece benzer mi?" sorusunu tek bakışta görsün.
-- NOT: hiçbir kombinasyon SENKRON GARANTİSİ değildir; metin bunu açıkça söyler.
local function match_note(it)
    local sc = tonumber(it.score) or 0
    local color, txt, plain

    -- 1) Bölüm/sezon uyumu (dizi ise en belirleyici ölçüt)
    local q_s, q_e = nil, nil
    if S.query then
        q_s = tonumber(S.query.season)
        q_e = tonumber(S.query.episode)
    end
    local i_s = tonumber(it.season)
    local i_e = tonumber(it.episode)
    if q_e and i_e then
        if q_e ~= i_e then
            return "FF9A6B", "farklı bölüm (S%02dE%02d)", string.format("farklı bölüm (S%02dE%02d)", i_s or 0, i_e)
        elseif q_s and i_s and q_s ~= i_s then
            return "FFCC66", "farklı sezon (S%02d)", string.format("farklı sezon (S%02d)", i_s)
        else
            -- bölüm tutuyor; fps de tutuyorsa tam uyum, tutmuyorsa uyarı
            local mfps = tonumber(S.media and S.media.fps) or 0
            local ifps = tonumber(it.fps) or 0
            if mfps > 1 and ifps > 1 and math.abs(mfps - ifps) > 0.2 then
                return "FFCC66", "bölüm uyumlu · fps farklı (%.3g/%.3g)",
                    string.format("bölüm uyumlu · fps farklı (%.3g/%.3g)", mfps, ifps)
            end
            return "70EE80", "✓ bölüm uyumlu", "✓ bölüm uyumlu"
        end
    end

    -- 2) Film: yıl uyumu
    local q_y = S.query and tonumber(S.query.year) or nil
    local i_y = tonumber(it.year)
    if q_y and i_y then
        if q_y == i_y then return "70EE80", "✓ yıl uyumlu (%d)", string.format("✓ yıl uyumlu (%d)", i_y) end
        return "FF9A6B", "farklı yıl (%d)", string.format("farklı yıl (%d)", i_y)
    end

    -- 3) fps uyumu: en sık eşitleme kayması sebebi
    local mfps = tonumber(S.media and S.media.fps) or 0
    local ifps = tonumber(it.fps) or 0
    if mfps > 1 and ifps > 1 and math.abs(mfps - ifps) > 0.2 then
        return "FFCC66", "fps farklı (%.3g/%.3g)", string.format("fps farklı (%.3g/%.3g)", mfps, ifps)
    end

    -- 4) Yalnızca puan var
    if sc >= 45 then return "70EE80", "güçlü eşleşme", "güçlü eşleşme" end
    if sc >= 15 then return "FFCC66", "benzer başlık", "benzer başlık" end
    return "9AA4B4", "zayıf eşleşme", "zayıf eşleşme"
end
_G.trsub_match_note = match_note

local function uosc_item_hint(it)
    local plain = {}
    local ass = {}
    local sc = tonumber(it.score) or 0
    local sc_col = (sc >= 45) and "66EE77" or ((sc >= 15) and "55CCFF" or "9999BB")
    local sc_txt = string.format("%dp", sc)
    plain[#plain + 1] = sc_txt
    ass[#ass + 1] = string.format("{\\1a&H00&\\b1\\1c&H%s&}%s{\\b0}", sc_col, sc_txt)

    -- uyum açıklaması (bölüm/yıl/fps) — senkron garantisi DEĞİL
    local mc, mf, mp = match_note(it)
    plain[#plain + 1] = mp
    ass[#ass + 1] = string.format("{\\1a&H08&\\1c&H%s&}%s", mc, uosc_escape(string.format(mf, mp)))

    if it.fps then
        local t = tostring(it.fps) .. "fps"
        plain[#plain + 1] = t
        ass[#ass + 1] = "{\\1a&H28&\\1c&HE0E0E0&}" .. uosc_escape(t)
    end
    if it.author and it.author ~= "" then
        local t = trunc(it.author, 15)
        plain[#plain + 1] = t
        ass[#ass + 1] = "{\\1a&H20&\\1c&H80D8FF&}" .. uosc_escape(t)
    end
    if it.season or it.episode then
        local t = string.format("S%02dE%02d", tonumber(it.season) or 0, tonumber(it.episode) or 0)
        plain[#plain + 1] = t
        ass[#ass + 1] = "{\\1a&H10&\\1c&HFFB870&}" .. t
    end
    if it.pack then
        plain[#plain + 1] = "[PAKET]"
        ass[#ass + 1] = "{\\1a&H00&\\b1\\1c&HFF99DD&}[PAKET]{\\b0}"
    end
    if it.hash_match then
        plain[#plain + 1] = "[HASH]"
        ass[#ass + 1] = "{\\1a&H00&\\b1\\1c&H66EE77&}[HASH]{\\b0}"
    end
    if it.machine then
        plain[#plain + 1] = "[MT]"
        ass[#ass + 1] = "{\\1a&H10&\\1c&H50B8FF&}[MT]"
    end
    if it.hi then
        plain[#plain + 1] = "[HI]"
        ass[#ass + 1] = "{\\1a&H30&\\1c&HBBBBBB&}[HI]"
    end
    if it.browser_only then
        plain[#plain + 1] = "[WEB]"
        ass[#ass + 1] = "{\\1a&H10&\\1c&H70A0FF&}[WEB]"
    end
    if it.downloaded then
        plain[#plain + 1] = "✓"
        ass[#ass + 1] = "{\\1a&H00&\\b1\\1c&H66EE77&}✓ YÜKLENDİ{\\b0}"
    end
    return table.concat(plain, " · "), table.concat(ass, "{\\1a&H60&\\1c&H888888&} · ")
end

-- Sistem kontrolü satırı (alt menü) --------------------------------------
-- cmd=diagnose çıktısını okunur bir listeye çevirir.
local SYS_STATE_ICON = { ok = "check_circle", warn = "warning", fail = "error" }
local SYS_STATE_COLOR = { ok = "70EE80", warn = "FFCC66", fail = "FF6B6B" }
local SYS_STATE_LABEL = { ok = "sorun yok", warn = "uyarı", fail = "HATA" }

-- Sahne işaretleri (bookmark) satırı -------------------------------------
-- Backend'e <video>.trsub-bookmarks.json olarak yazılır; video taşınırsa
-- işaretler de birlikte gider. Bölüm işareti/intro aralığı için temel.
-- Eşitleme durum paneli ---------------------------------------------------
-- Eşitleme şu ana kadar "kara kutu"ydu: OSD "Eşitleniyor…" diyor, sonra sonuç
-- geliyordu. Bu panel seçili ses izini, aşamayı, geçen süreyi, motoru ve
-- yapılan kaydırmayı gösterir.
local function fmt_dur(sec)
    sec = math.max(0, tonumber(sec) or 0)
    local m = math.floor(sec / 60)
    local s = math.floor(sec % 60)
    return string.format("%d:%02d", m, s)
end

-- Görüntü profilleri (#5) --------------------------------------------------
-- crop_stretch.lua zaten kurulu; mevcut 3 buton AYNEN duruyor. Bu menü onların
-- üstüne tek geçişli anlaşılır profiller koyar.
-- Altyazı görünüm paneli (#6) --------------------------------------------
-- mpv'nin yerleşik sub-* özellikleri kullanılır. ASS/SSA altyazılarda gömülü
-- stil korunur (sub-ass-override=no), kullanıcı isterse zorla bastırılır.
local SUB_SIZES = { "36", "42", "48", "56", "64" }
local function sub_size_idx()
    local cur = tonumber(mp.get_property_number("sub-font-size")) or 42
    local best, bestd = 3, math.huge
    for i, v in ipairs(SUB_SIZES) do
        local d = math.abs(tonumber(v) - cur)
        if d < bestd then best, bestd = i, d end
    end
    return best
end

-- Akıllı sonraki bölüm (#8) ----------------------------------------------
-- Dosya adından/klasörden SxxExx çıkarıp aynı klasörde bir sonraki bölümü
-- arar. Görünür bildirim verir; otomatik geçiş varsayılan KAPALI.
local function guess_episode(path)
    local base = tostring(path or ""):match("([^/\\]+)$") or ""
    base = base:gsub("%%20", " ")
    local s, e = base:match("[Ss](%d%d?)[Ee](%d%d?)")
    if not s then
        s, e = base:match("[Ss](%d%d?)%s*[Ee](%d%d?)")
    end
    if s and e then return tonumber(s), tonumber(e) end
    return nil, nil
end

local function list_dir(dir)
    -- mp.utils.readdir her platformda var (mpv 0.32+); yoksa sessizce vazgeç.
    local rd = utils and utils.readdir
    if not rd then return nil end
    local ok, files = pcall(rd, dir, "files")
    if ok and type(files) == "table" then return files end
    return nil
end

local function find_next_episode()
    local path = mp.get_property("path") or ""
    if path == "" or path:match("^%a[%w+.-]*://") then return nil end
    local dir = path:match("^(.*)[/\\][^/\\]+$")
    if not dir then return nil end
    local listing = list_dir(dir)
    if not listing then return nil end

    local exts = { mkv = true, mp4 = true, avi = true, m4v = true, mov = true, webm = true, ts = true, wmv = true }
    local s, e = guess_episode(path)
    local cands = {}
    for _, name in ipairs(listing) do
        local ext = tostring(name):lower():match("%.(%w+)$")
        if ext and exts[ext] then
            local ns, ne = guess_episode(name)
            if ns and ne then
                cands[#cands + 1] = { name = name, s = ns, e = ne }
            end
        end
    end
    if #cands == 0 or not e then return nil end
    table.sort(cands, function(a, b)
        if a.s ~= b.s then return a.s < b.s end
        return a.e < b.e
    end)
    for _, c in ipairs(cands) do
        if (not s or c.s == s) and c.e > e then
            return dir .. "/" .. c.name, c.s, c.e
        end
    end
    return nil
end

local function play_next_episode(force)
    local next_path, ns, ne = find_next_episode()
    if not next_path then
        osd("Sonraki bölüm bulunamadı (aynı klasörde daha yüksek bölüm yok)", 4)
        return false
    end
    local auto = tostring(o.auto_next_episode or "no") == "yes"
    if not auto and not force then
        osd(string.format("Sonraki bölüm: S%02dE%02d — oynatmak için tekrar tıkla / Alt+N", ns or 0, ne or 0), 5)
        _G.trsub_next_pending = next_path
        return true
    end
    _G.trsub_next_pending = nil
    osd(string.format("▶ Sonraki bölüm: S%02dE%02d", ns or 0, ne or 0), 3)
    mp.commandv("loadfile", next_path, "replace")
    return true
end

_G.trsub_play_next = play_next_episode

-- İzleme geçmişi ve favoriler (#12) --------------------------------------
-- mpv'nin watch-later kayıtları backend'de okunur; burada listelenir.
-- Devam et = dosyayı açar, favori = video yolunu kaydeder.
function build_history_row(items)
    local running = S.history_running
    local hist = S.history_list or {}
    local favs = S.favorites or {}
    local fav_set = {}
    for _, f in ipairs(favs) do fav_set[f.path] = true end

    local children = {}
    -- en çok işe yarayan: bu videoyu favorile
    local cur = mp.get_property("path") or ""
    local cur_is_fav = cur ~= "" and fav_set[cur] == true
    children[#children + 1] = {
        title = cur_is_fav and "Favorilerden çıkar" or "Bu videoyu favorilere ekle",
        icon = cur_is_fav and "star" or "star_border",
        value = cur_is_fav and "fav_remove" or "fav_add",
        keep_open = true,
        actions = { { name = "run", icon = "star", label = cur_is_fav and "Favorilerden çıkar" or "Favorilere ekle" } },
    }

    if #hist == 0 then
        children[#children + 1] = {
            title = running and "Geçmiş okunuyor…" or "Geçmiş boş (henüz yarım kalan video yok)",
            icon = "history", value = "history_info", keep_open = true, selectable = false,
        }
    end
    local shown = 0
    for _, h in ipairs(hist) do
        if shown >= 8 then break end
        shown = shown + 1
        local label = tostring(h.title or "?")
        if #label > 34 then label = label:sub(1, 33) .. "…" end
        local pos = tostring(h.display_pos or "")
        local is_fav = fav_set[h.video or ""] == true
        children[#children + 1] = {
            title = (is_fav and "★ " or "") .. label,
            ass_safe_title = string.format("{\\1c&H%s&}%s%s",
                is_fav and "FFD166" or "E6ECF5", is_fav and "★ " or "", uosc_escape(label)),
            hint = pos,
            ass_safe_hint = string.format("{\\1a&H30&\\1c&HB0C0D0&}%s", uosc_escape(pos)),
            icon = is_fav and "star" or "history",
            value = "resume_" .. tostring(shown),
            keep_open = true,
            actions = { { name = "run", icon = "play_arrow", label = "Bu videoyu kaldığı yerden aç" } },
        }
    end

    local row = {
        title = "Devam et / favoriler",
        ass_safe_title = "{\\b1\\1c&H8FD8FF&}Devam et / favoriler{\\b0}",
        hint = string.format("%d geçmiş · %d favori", tonumber(S.history_total) or #hist, #favs),
        ass_safe_hint = "{\\1a&H25&\\1c&HB0C0D0&}geçmiş · favori",
        icon = "history",
        value = "history",
        keep_open = true,
        items = children,
        actions = { { name = "run", icon = "history", label = "Yarım kalan videolar ve favoriler" } },
    }
    if items then items[#items + 1] = row end
    return row
end

-- Geçmişi backend'den tazele
function refresh_history(cb)
    if S.history_running then return end
    S.history_running = true
    run_backend({ cmd = "history", action = "list" }, function(data, err)
        S.history_running = false
        if not data or not data.ok then
            log("geçmiş okunamadı: " .. tostring(err or (data and data.error)))
            refresh_open_menu()
            if cb then cb() end
            return
        end
        S.history_list = data.history or {}
        S.history_total = tonumber(data.history_total) or #S.history_list
        S.favorites = data.favorites or {}
        refresh_open_menu()
        if cb then cb() end
    end, true)
end

_G.trsub_refresh_history = refresh_history

function build_nextepisode_row(items)
    local next_path, ns, ne = find_next_episode()
    local auto = tostring(o.auto_next_episode or "no") == "yes"
    local label = next_path and string.format("S%02dE%02d hazır", ns or 0, ne or 0) or "bulunamadı"
    local children = {
        {
            title = next_path and ("Sonraki bölümü oynat (" .. label .. ")") or "Sonraki bölüm bulunamadı",
            icon = "skip_next",
            value = "next_episode",
            keep_open = true,
            selectable = false,
            actions = { { name = "run", icon = "skip_next", label = "Aynı klasördeki bir sonraki bölümü aç" } },
        },
        {
            title = (auto and "✓ " or "") .. "Otomatik geçiş: " .. (auto and "açık" or "kapalı"),
            ass_safe_title = string.format("{\\1c&H%s&}%sOtomatik geçiş: %s",
                auto and "70EE80" or "FFFFFF", auto and "✓ " or "", auto and "açık" or "kapalı"),
            icon = "autoplay",
            value = "auto_next_toggle",
            keep_open = true,
            actions = { { name = "run", icon = "autoplay", label = "Bölüm bitince sonrakine otomatik geç" } },
        },
    }
    local row = {
        title = "Sonraki bölüm",
        ass_safe_title = "{\\b1\\1c&H8FD8FF&}Sonraki bölüm{\\b0}",
        hint = label .. (auto and " · otomatik" or ""),
        ass_safe_hint = string.format("{\\1a&H25&\\1c&H%s&}%s", next_path and "70EE80" or "9AA4B4", uosc_escape(label)),
        icon = "skip_next",
        value = "nextepisode",
        keep_open = true,
        items = children,
        actions = { { name = "run", icon = "skip_next", label = "Sonraki bölüme geç (Alt+N)" } },
    }
    if items then items[#items + 1] = row end
    return row
end

function build_subappearance_row(items)
    local size = mp.get_property_number("sub-font-size") or 42
    local pos_y = mp.get_property_number("sub-pos") or 95
    local border = mp.get_property_number("sub-border-size") or 2.0
    local override = tostring(mp.get_property("sub-ass-override") or "yes")
    local ass_kept = (override == "no" or override == "scale")
    local children = {
        {
            title = string.format("Yazı boyutu: %d", math.floor(size + 0.5)),
            icon = "format_size",
            value = "sub_size",
            keep_open = true,
            actions = {
                { name = "inc", icon = "add", label = "Yazıyı büyüt" },
                { name = "dec", icon = "remove", label = "Yazıyı küçült" },
            },
        },
        {
            title = string.format("Konum (dikey): %d%%", math.floor(pos_y + 0.5)),
            icon = "vertical_align_bottom",
            value = "sub_pos",
            keep_open = true,
            actions = {
                { name = "up", icon = "arrow_upward", label = "Altyazıyı yukarı taşı" },
                { name = "down", icon = "arrow_downward", label = "Altyazıyı aşağı taşı" },
            },
        },
        {
            title = string.format("Kenarlık kalınlığı: %.1f", border),
            icon = "border_outer",
            value = "sub_border",
            keep_open = true,
            actions = {
                { name = "inc", icon = "add", label = "Kenarlığı kalınlaştır" },
                { name = "dec", icon = "remove", label = "Kenarlığı incelt" },
            },
        },
        {
            title = "Renk: beyaz (varsayılan)",
            icon = "palette",
            value = "sub_color_white",
            keep_open = true,
            actions = { { name = "run", icon = "palette", label = "Altyazı rengini beyaz yap" } },
        },
        {
            title = "Renk: sarı (yüksek okunurluk)",
            icon = "palette",
            value = "sub_color_yellow",
            keep_open = true,
            actions = { { name = "run", icon = "palette", label = "Altyazı rengini sarı yap" } },
        },
        {
            title = (ass_kept and "✓ " or "") .. "Anime ASS stillerini koru",
            ass_safe_title = string.format("{\\1c&H%s&}%sAnime ASS stillerini koru",
                ass_kept and "70EE80" or "FFFFFF", ass_kept and "✓ " or ""),
            icon = "style",
            value = "sub_ass_keep",
            keep_open = true,
            actions = { { name = "run", icon = "style", label = "ASS/SSA dosyasının kendi stilini koru (sub-ass-override=no)" } },
        },
    }
    local row = {
        title = "Altyazı görünümü",
        ass_safe_title = "{\\b1\\1c&H8FD8FF&}Altyazı görünümü{\\b0}",
        hint = string.format("%d px · %d%% · ASS %s", math.floor(size + 0.5), math.floor(pos_y + 0.5), ass_kept and "korunur" or "ezilir"),
        ass_safe_hint = "{\\1a&H25&\\1c&HB0C0D0&}boyut · konum · kenarlık",
        icon = "subtitles",
        value = "subappearance",
        keep_open = true,
        items = children,
        actions = { { name = "run", icon = "subtitles", label = "Altyazı boyutu/konumu/kenarlığı" } },
    }
    if items then items[#items + 1] = row end
    return row
end

-- Gece sesi / diyalog netliği (#7) ---------------------------------------
-- mpv'nin af (audio filter) zincirini kullanır; orijinal sese dönüş var.
local NIGHT_CHAIN = "acompressor=threshold=-18dB:ratio=3:attack=20:release=300,dynaudnorm=f=200:g=15"
function build_nightsound_row(items)
    local af = tostring(mp.get_property("af") or "")
    local on = af:find("acompressor", 1, true) ~= nil
    local children = {
        {
            title = (on and "✓ " or "") .. "Gece sesi (sesi sıkıştır, diyalogu yükselt)",
            ass_safe_title = string.format("{\\1c&H%s&}%sGece sesi", on and "70EE80" or "FFFFFF", on and "✓ " or ""),
            icon = on and "check_circle" or "nightlight",
            value = "night_toggle",
            keep_open = true,
            actions = { { name = "run", icon = "nightlight", label = "Sessiz sahneleri yükselt, patlamaları kıs" } },
        },
        {
            title = "Orijinal sese dön",
            icon = "undo",
            value = "night_off",
            keep_open = true,
            separator = true,
            actions = { { name = "run", icon = "undo", label = "Ses filtresini kaldır" } },
        },
    }
    local row = {
        title = "Gece sesi / diyalog",
        ass_safe_title = "{\\b1\\1c&H8FD8FF&}Gece sesi / diyalog{\\b0}",
        hint = on and "açık" or "kapalı",
        ass_safe_hint = string.format("{\\1a&H25&\\1c&H%s&}%s", on and "70EE80" or "9AA4B4", on and "açık" or "kapalı"),
        icon = "nightlight",
        value = "nightsound",
        keep_open = true,
        items = children,
        actions = { { name = "run", icon = "nightlight", label = "Gece sesi / diyalog sıkıştırma" } },
    }
    if items then items[#items + 1] = row end
    return row
end

function build_viewprofiles_row(items)
    local cur = "original"
    local ok, v = pcall(function()
        if _G.crop_stretch__profile then return _G.crop_stretch__profile() end
        return "original"
    end)
    if ok and v then cur = tostring(v) end

    local names = {
        { "original", "Orijinal (kırpma yok)", "crop_free" },
        { "fit", "Sığdır (siyah barlar)", "fit_screen" },
        { "fill", "Doldur (orantılı zoom)", "crop" },
        { "stretch", "Uzat (ekrana yapıştır)", "aspect_ratio" },
    }
    local children = {}
    for _, n in ipairs(names) do
        local active = (cur == n[1])
        children[#children + 1] = {
            title = (active and "✓ " or "") .. n[2],
            ass_safe_title = string.format("{\\1c&H%s&}%s%s",
                active and "70EE80" or "FFFFFF", active and "✓ " or "", uosc_escape(n[2])),
            icon = n[3],
            value = "view_" .. n[1],
            keep_open = true,
            actions = { { name = "run", icon = n[3], label = n[2] .. " profilini uygula" } },
        }
    end
    local row = {
        title = "Görüntü profili",
        ass_safe_title = "{\\b1\\1c&H8FD8FF&}Görüntü profili{\\b0}",
        hint = cur,
        ass_safe_hint = string.format("{\\1a&H25&\\1c&HB0C0D0&}şu an: %s", uosc_escape(cur)),
        icon = "aspect_ratio",
        value = "viewprofiles",
        keep_open = true,
        items = children,
        actions = { { name = "run", icon = "aspect_ratio", label = "Görüntü profilini seç (orijinal/sığdır/doldur/uzat)" } },
    }
    if items then items[#items + 1] = row end
    return row
end

-- İki altyazıyı birlikte gösterme (#9) ------------------------------------
-- mpv'nin yerleşik secondary-sub özelliği kullanılır; şu an seçili olan
-- altyazı birincil, seçilen diğeri ikincil olur.
function build_dualsub_row(items)
    local tracks, primary = {}, nil
    for _, t in ipairs(mp.get_property_native("track-list") or {}) do
        if t.type == "sub" then
            tracks[#tracks + 1] = t
            if t.selected then primary = t end
        end
    end
    local sec_id = mp.get_property_number("secondary-sid")
    local sec_label = "kapalı"
    if sec_id then
        for _, t in ipairs(tracks) do
            if t.id == sec_id then
                sec_label = tostring(t.lang or "?") .. (t.external and " (harici)" or "")
            end
        end
    end
    local children = {}
    for i, t in ipairs(tracks) do
        local lab = string.format("%d. %s%s", i, tostring(t.lang or "?"),
            t.external and " · harici" or " · gömülü")
        if primary and t.id == primary.id then lab = lab .. "  (birincil)" end
        if sec_id and t.id == sec_id then lab = lab .. "  (ikincil)" end
        children[#children + 1] = {
            title = lab,
            ass_safe_title = "{\\1c&H" .. (t.id == sec_id and "70EE80" or "E6ECF5") .. "&}" .. uosc_escape(lab),
            icon = (t.id == sec_id) and "check_circle" or "subtitles",
            value = "dual_pick_" .. tostring(t.id),
            keep_open = true,
            actions = { { name = "run", icon = "subtitles", label = "Bu izi ikincil altyazı yap" } },
        }
    end
    children[#children + 1] = {
        title = "İkincil altyazıyı kapat",
        icon = "close",
        value = "dual_off",
        keep_open = true,
        separator = true,
        actions = { { name = "run", icon = "close", label = "İki altyazı gösterimini kapat" } },
    }
    local row = {
        title = "İki altyazıyı birlikte göster",
        ass_safe_title = "{\\b1\\1c&H8FD8FF&}İki altyazıyı birlikte göster{\\b0}",
        hint = "ikincil: " .. sec_label,
        ass_safe_hint = string.format("{\\1a&H25&\\1c&HB0C0D0&}ikincil: %s", uosc_escape(sec_label)),
        icon = "subtitles",
        value = "dualsub",
        keep_open = true,
        items = children,
        actions = { { name = "run", icon = "subtitles", label = "Türkçe + İngilizce gibi iki altyazıyı birlikte göster" } },
    }
    if items then items[#items + 1] = row end
    return row
end

-- İntro / jenerik atlama (#11) -------------------------------------------
-- SponsorBlock zaten kurulu ve çalışıyor (scripts/sponsorblock.lua).
-- Buradan yalnızca "aç/kapat" ve "bu videoda kategori atlama" bilgisi verilir.
function build_intro_row(items)
    local sb = false
    local ok = pcall(function()
        sb = (mp.get_property_native("sponsorblock") ~= nil)
    end)
    -- sponsorblock script-message ile de yoklanamaz; varlığını script listesinden anlarız
    local loaded = false
    for _, name in ipairs(mp.get_property_native("script-list") or {}) do
        if tostring(name):lower():find("sponsorblock") then loaded = true end
    end
    local cfg_sb = tostring(o.sponsorblock_categories or "intro,sponsor,outro")
    local children = {
        {
            title = "Bu videoda atlanabilir bölümü atla",
            icon = "skip_next",
            value = "intro_skip_now",
            keep_open = true,
            actions = { { name = "run", icon = "skip_next", label = "Sıradaki sponsor/intro aralığına atla (SponsorBlock)" } },
        },
        {
            title = loaded and "SponsorBlock: yüklü ✓" or "SponsorBlock: yüklü değil",
            icon = loaded and "check_circle" or "warning",
            value = "intro_info",
            keep_open = true,
            selectable = false,
            hint = loaded and "hazır" or "scripts/sponsorblock.lua eksik",
        },
        {
            title = "Kategoriler: " .. cfg_sb,
            icon = "tune",
            value = "intro_info",
            keep_open = true,
            selectable = false,
            hint = "trsub.conf: sponsorblock_categories",
        },
    }
    local row = {
        title = "İntro / jenerik atlama",
        ass_safe_title = "{\\b1\\1c&H8FD8FF&}İntro / jenerik atlama{\\b0}",
        hint = loaded and "SponsorBlock hazır" or "SponsorBlock yok",
        ass_safe_hint = string.format("{\\1a&H25&\\1c&H%s&}%s",
            loaded and "70EE80" or "FFCC66", loaded and "SponsorBlock hazır" or "SponsorBlock yok"),
        icon = "skip_next",
        value = "intro",
        keep_open = true,
        items = children,
        actions = { { name = "run", icon = "skip_next", label = "SponsorBlock ile intro/jenerik atlama" } },
    }
    if items then items[#items + 1] = row end
    return row
end

function build_syncstatus_row(items)
    local running = S.syncing
    local last = S.sync_last
    local elapsed = 0
    if running and S.sync_started then elapsed = (mp.get_time() or 0) - S.sync_started end

    local hint_plain, hint_col, icon
    if running then
        hint_plain = string.format("%s · %s", tostring(S.sync_stage or "eşitleniyor"), fmt_dur(elapsed))
        hint_col, icon = "60C8FF", "spinner"
    elseif last then
        if last.ok then
            local off = last.offset_ms
            local off_txt = off and string.format("%+.2f sn", off / 1000.0) or "-"
            hint_plain = string.format("✓ %s · %s", tostring(last.engine or ""), off_txt)
            hint_col, icon = "70EE80", "check_circle"
        else
            hint_plain = "✗ " .. trunc(tostring(last.summary or "hata"), 40)
            hint_col, icon = "FF6B6B", "error"
        end
    else
        hint_plain, hint_col, icon = "henüz eşitlenmedi", "9AA4B4", "sync"
    end

    local children = {}
    children[#children + 1] = {
        title = "Otomatik eşitle",
        icon = "sync",
        value = "sync_start",
        keep_open = true,
        actions = { { name = "run", icon = "sync", label = "LAPSE/alass ile altyazıyı videoya hizala (Alt+S)" } },
    }
    if running then
        children[#children + 1] = {
            title = "İptal et",
            icon = "cancel",
            value = "sync_cancel",
            keep_open = true,
            actions = { { name = "run", icon = "cancel", label = "Süren eşitlemeyi iptal et" } },
        }
    elseif S.sync_state then
        children[#children + 1] = {
            title = "Eşitlemeyi geri al",
            icon = "undo",
            value = "sync_undo",
            keep_open = true,
            actions = { { name = "run", icon = "undo", label = "Orijinal altyazıya dön (Alt+Z)" } },
        }
    end

    local function info(t, h)
        children[#children + 1] = {
            title = t, hint = h or "", icon = "chevron_right",
            value = "sync_info", keep_open = true, selectable = false,
        }
    end
    if running then
        info("Aşama", tostring(S.sync_stage or "eşitleniyor"))
        info("Geçen süre", fmt_dur(elapsed))
        info("Seçili ses", tostring(S.sync_audio_label or "-"))
        info("Motor", "LAPSE → alass (otomatik sıra)")
    elseif last then
        info("Motor", tostring(last.engine or "-") .. (last.verdict and (" · " .. tostring(last.verdict)) or ""))
        info("Süre", (last.elapsed and string.format("%.1f sn", last.elapsed)) or "-")
        if last.offset_ms ~= nil then
            info("Kaydırma", string.format("%+.2f sn", last.offset_ms / 1000.0))
        end
        if last.cues_in or last.cues_out then
            info("Satır", string.format("%s → %s", tostring(last.cues_in or "?"), tostring(last.cues_out or "?")))
        end
        info("Sonuç", trunc(tostring(last.summary or ""), 60))
        for _, t in ipairs(last.engines_tried or {}) do
            local mark = t.ok and "✓" or "✗"
            info(string.format("%s %s", mark, tostring(t.engine or "?")),
                 string.format("%s · %.1f sn", tostring(t.verdict or (t.ok and "ok" or "hata")), tonumber(t.elapsed) or 0))
        end
    end

    local row = {
        title = "Eşitleme durumu",
        ass_safe_title = "{\\b1\\1c&H8FD8FF&}Eşitleme durumu{\\b0}",
        hint = hint_plain,
        ass_safe_hint = string.format("{\\1a&H15&\\1c&H%s&}%s", hint_col, uosc_escape(hint_plain)),
        icon = icon,
        value = "syncstatus",
        keep_open = true,
        items = children,
        actions = { { name = "run", icon = "sync", label = "Eşitleme durumunu aç" } },
    }
    if items then items[#items + 1] = row end
    return row
end

function build_bookmarks_row(items)
    local marks = S.marks or {}
    local hint_plain = (#marks > 0) and string.format("%d işaret", #marks) or "henüz işaret yok"
    local hint_col = (#marks > 0) and "8FD8FF" or "9AA4B4"
    local children = {}
    children[#children + 1] = {
        title = "Şu anki konumu işaretle",
        icon = "bookmark_add",
        value = "mark_add",
        keep_open = true,
        actions = { { name = "run", icon = "bookmark_add", label = "Oynatıcının şu anki zamanını listeye kaydet" } },
    }
    for i, m in ipairs(marks) do
        local t = tostring(m.display or "")
        local lab = tostring(m.label or t)
        children[#children + 1] = {
            title = string.format("%s  %s", t, trunc(lab, 40)),
            ass_safe_title = string.format("{\\1c&H8FD8FF&}%s{\\1c&HFFFFFF&}  %s",
                uosc_escape(t), uosc_escape(trunc(lab, 40))),
            hint = "tıkla: buraya atla",
            ass_safe_hint = "{\\1a&H30&\\1c&HB0C0D0&}tıkla: buraya atla",
            icon = "bookmark",
            value = "mark_goto_" .. i,
            keep_open = false,
            actions = { { name = "delete", icon = "delete", label = "Bu işareti sil" } },
        }
    end
    if #marks > 0 then
        children[#children + 1] = {
            title = "Tüm işaretleri sil",
            icon = "delete_sweep",
            value = "mark_clear",
            keep_open = true,
            separator = true,
            actions = { { name = "run", icon = "delete_sweep", label = "Bu videonun tüm işaretlerini sil" } },
        }
    end
    local row = {
        title = "Sahne işaretleri",
        ass_safe_title = "{\\b1\\1c&H8FD8FF&}Sahne işaretleri{\\b0}",
        hint = hint_plain,
        ass_safe_hint = string.format("{\\1a&H20&\\1c&H%s&}%s", hint_col, uosc_escape(hint_plain)),
        icon = "bookmark",
        value = "bookmarks",
        keep_open = true,
        items = children,
        actions = { { name = "run", icon = "bookmark_add", label = "Şu anki konumu işaretle (Alt+B)" } },
    }
    if items then items[#items + 1] = row end
    return row
end

function build_syscheck_row(items)
    local rep = S.sys_report
    local hint_plain, hint_ass, icon
    if S.sys_running then
        hint_plain, hint_ass, icon = "taranıyor…", "{\\1a&H20&\\1c&H60C8FF&}taranıyor…", "spinner"
    elseif not rep then
        hint_plain, hint_ass, icon = "henüz taranmadı", "{\\1a&H30&\\1c&HB0C0D0&}henüz taranmadı", "tune"
    else
        local nfail, nwarn = 0, 0
        for _, c in ipairs(rep.checks or {}) do
            if c.state == "fail" then nfail = nfail + 1
            elseif c.state == "warn" then nwarn = nwarn + 1 end
        end
        local col = nfail > 0 and "FF6B6B" or (nwarn > 0 and "FFCC66" or "70EE80")
        hint_plain = tostring(rep.summary or "")
        hint_ass = string.format("{\\1a&H00&\\b1\\1c&H%s&}%s{\\b0}", col, uosc_escape(hint_plain))
        icon = nfail > 0 and "error" or (nwarn > 0 and "warning" or "check_circle")
    end

    local children = {}
    children[#children + 1] = {
        title = "Yeniden tara",
        icon = "refresh",
        value = "sys_rerun",
        keep_open = true,
        actions = { { name = "run", icon = "refresh", label = "Motorları, FFmpeg'i, diski ve biçimleri yeniden denetle" } },
    }
    for _, c in ipairs((rep and rep.checks) or {}) do
        local st = tostring(c.state or "warn")
        local col = SYS_STATE_COLOR[st] or "B0C0D0"
        local det = tostring(c.detail or "")
        local hint = tostring(c.hint or "")
        children[#children + 1] = {
            title = tostring(c.name or "?") .. " — " .. (SYS_STATE_LABEL[st] or st),
            ass_safe_title = string.format("{\\1c&H%s&}%s{\\1c&HFFFFFF&} — %s",
                col, uosc_escape(tostring(c.name or "?")), SYS_STATE_LABEL[st] or st),
            hint = det,
            ass_safe_hint = string.format("{\\1a&H10&\\1c&H%s&}%s", col, uosc_escape(det)),
            icon = SYS_STATE_ICON[st] or "help",
            value = "sys_info",
            keep_open = true,
            actions = (hint ~= "" and { { name = "sys_hint", icon = "info", label = hint } }) or nil,
        }
    end

    local row = {
        title = "Sistem kontrolü (motorlar · FFmpeg · disk)",
        ass_safe_title = "{\\b1\\1c&H8FD8FF&}Sistem kontrolü{\\b0}",
        hint = hint_plain,
        ass_safe_hint = hint_ass,
        icon = icon,
        value = "syscheck",
        separator = true,
        keep_open = true,
        items = children,
        actions = { { name = "run", icon = "tune", label = "Sistem kontrolünü aç" } },
    }
    if items then items[#items + 1] = row end
    return row
end

local function build_uosc_menu()
    S.uosc_items = {}
    S.uosc_locals = {}
    S.uosc_providers = {}
    local best, total = best_item()
    local title = S.display ~= "" and S.display or (S.media and S.media.filename or "")
    local footnote
    if S.downloading then
        footnote = "⏳ Altyazı indiriliyor ve yükleniyor…"
    elseif S.running > 0 then
        footnote = string.format("Aranıyor… (%d site bekleniyor) · Sonuç satırına tıkla: indir+yükle", S.running)
    else
        local errors, skipped = 0, 0
        for _, result in pairs(S.results) do
            if result.status == "error" then errors = errors + 1
            elseif result.status == "skipped" then skipped = skipped + 1 end
        end
        footnote = string.format("%d sonuç · satıra tıkla: indir+yükle · ⋮: işlem · Esc: kapat", total)
        if errors + skipped > 0 then
            footnote = footnote .. string.format(" · kaynak durumu: %d hata, %d atlandı · sorunlu satıra tıkla: ayar/website", errors, skipped)
            footnote = footnote .. " · API/DNS sorunu: satıra tıkla · bot/403/bakım dış servis/ağ kaynaklı olabilir"
        end
    end
    -- puanın ne anlama geldiğini ve bunun senkron garantisi OLMADIĞINI açıkça yaz
    footnote = footnote .. " · puan = başlık/bölüm benzerliği · senkron garantisi değildir"
    if S.notice and S.notice ~= "" then footnote = S.notice .. " · " .. footnote end

    local items = {}
    if best then
        local blabel = best.label or LABELS[best.provider] or best.provider or "?"
        local bsc = tonumber(best.score) or 0
        local bhint = string.format("[%s] %dp", blabel, bsc)
        items[#items + 1] = {
            title = "En iyi eşleşme",
            ass_safe_title = "{\\b1\\1c&H70EE80&}⚡ En iyi eşleşme{\\b0}",
            hint = bhint,
            ass_safe_hint = string.format("{\\1a&H00&\\b1\\1c&H70EE80&}%s{\\b0}", uosc_escape(bhint)),
            icon = "bolt",
            bold = true,
            value = "best",
            keep_open = false,
        }
    end
    if total > 1 then
        items[#items + 1] = {
            title = "Sıradaki sonucu dene",
            icon = "skip_next",
            value = "try_next",
            keep_open = true,
            actions = {
                { name = "try_next", icon = "skip_next", label = "Senkron/kalite tutmadıysa bir sonraki en iyi altyazıyı indir" },
            },
        }
    end
    items[#items + 1] = {
        title = "Film / dizi ara…",
        ass_safe_title = "{\\b1\\1c&HFFD466&}Film / dizi ara…{\\b0}",
        icon = "search",
        value = "manual",
        keep_open = true,
        actions = {
            { name = "open_search", icon = "search", label = "Film, dizi veya anime adıyla altyazı ara" },
        },
    }
    items[#items + 1] = {
        title = "Diğer işlemler",
        ass_safe_title = "{\\b1\\1c&H70EE80&}Diğer işlemler{\\b0}",
        icon = "more_horiz",
        items = {
            build_syscheck_row(nil),
            build_syncstatus_row(nil),
            build_viewprofiles_row(nil),
            build_subappearance_row(nil),
            build_nextepisode_row(nil),
            build_history_row(nil),
            build_nightsound_row(nil),
            build_dualsub_row(nil),
            build_intro_row(nil),
            build_bookmarks_row(nil),
            {
                title = "Kaynakları kontrol et",
                icon = "network_check",
                value = "verify",
                keep_open = true,
                actions = {
                    { name = "run", icon = "network_check", label = "Kaynakları ara ve durumlarını göster; indirme yapma" },
                },
            },
            {
                title = S.running > 0 and "Aramayı baştan başlat" or "Yeniden ara",
                icon = "refresh",
                value = "research",
                keep_open = true,
                actions = {
                    { name = "run", icon = "refresh", label = S.running > 0 and "Devam eden aramayı iptal edip tüm kaynakları tara" or "Tüm etkin kaynaklarda yeniden ara" },
                },
            },
            {
                title = "Gömülü Türkçe altyazıyı çıkar",
                icon = "content_cut",
                value = "extract_embedded",
                separator = true,
                keep_open = true,
                actions = {
                    { name = "run", icon = "content_cut", label = "Videonun içindeki Türkçe altyazı izini .srt olarak dışa aktar" },
                },
            },
            {
                title = "Altyazı araçları (kaydır · eşitle · klasör · sil)",
                icon = "tune",
                value = "tools_bar",
                keep_open = true,
                actions = {
                    { name = "open_tools", icon = "tune", label = "İmlecin üstünde araç panelini aç" },
                },
            },
            {
                title = S.hide_mt and "Makine çevirileri: GİZLİ (göster)" or "Makine çevirilerini gizle",
                icon = "translate",
                value = "toggle_mt",
                keep_open = true,
                actions = {
                    { name = "toggle_mt", icon = "translate", label = "MT (makine çevirisi) sonuçlarını listeden gizle veya geri getir" },
                },
            },
            {
                title = "trsub.log dosyasını aç",
                icon = "description",
                value = "open_log",
                keep_open = true,
                actions = {
                    { name = "open_log", icon = "description", label = "Son aramaların/hataların kaydını metin düzenleyicide aç" },
                },
            },
            {
                title = "Altyazı klasörünü aç",
                icon = "folder_open",
                value = "open_subs_folder",
                keep_open = true,
                actions = {
                    { name = "open_folder", icon = "folder_open", label = "İndirilen altyazıların klasörünü dosya yöneticisinde aç" },
                },
            },
        },
    }
    local doh_cur = tostring(o.dns_over_https or "cloudflare"):lower()
    local subdl_ok = tostring(o.subdl_api_key or ""):match("%S") ~= nil
    local subsource_ok = tostring(o.subsource_api_key or ""):match("%S") ~= nil
    local altyazidb_api_ok = tostring(o.altyazidb_api_key or ""):match("%S") ~= nil
    local anizium_ok = tostring(o.anizium_session or ""):match("%S") ~= nil
    local os_ok = tostring(o.opensubtitles_api_key or ""):match("%S") ~= nil
    local proxy_cur = tostring(o.proxy or "")
    items[#items + 1] = {
        title = "Ağ / API ayarları",
        ass_safe_title = "{\\b1\\1c&HFF99DD&}Ağ / API ayarları{\\b0}",
        icon = "tune",
        footnote = "Tıkla: API anahtarını gir · sağ ikon: anahtar sayfası · Esc / ←: ana menüye dön. DoH çözümü, ağın resolver erişimine bağlıdır; garanti değildir.",
        items = {
            {
                title = "SubDL API anahtarı gir",
                ass_safe_title = "{\\1c&HD8E248&}SubDL API anahtarı gir",
                hint = subdl_ok and "girildi · test et" or "eksik (ücretsiz)",
                ass_safe_hint = subdl_ok and "{\\1a&H00&\\1c&H70EE80&}girildi · test et" or "{\\1a&H25&\\1c&H80C8FF&}eksik · tıkla gir",
                icon = "key",
                value = "cfg_subdl",
                keep_open = true,
                actions = { { name = "open_site", icon = "open_in_new", label = "SubDL API anahtarı sayfasını aç" } },
            },
            {
                title = "AltyaziDB resmî API anahtarı gir (opsiyonel)",
                ass_safe_title = "{\\1c&H9BE86B&}AltyaziDB resmî API anahtarı gir (opsiyonel)",
                hint = altyazidb_api_ok and "anahtar girildi · zengin meta veri" or "anahtarsız sürüm etkin",
                ass_safe_hint = altyazidb_api_ok and "{\\1a&H00&\\1c&H70EE80&}anahtar girildi · fps/süre/paket bilgisi" or "{\\1a&H25&\\1c&H9BE86B&}anahtarsız sürüm etkin · tıkla gir",
                icon = "key",
                value = "cfg_altyazidb_api",
                keep_open = true,
                actions = { { name = "open_site", icon = "open_in_new", label = "AltyaziDB API profil sayfasını aç" } } ,
            },
            {
                title = "SubSource kişisel API anahtarı gir",
                ass_safe_title = "{\\1c&H60C8FF&}SubSource kişisel API anahtarı gir",
                hint = subsource_ok and "girildi · test et" or "gerekli · kişisel anahtar",
                ass_safe_hint = subsource_ok and "{\\1a&H00&\\1c&H70EE80&}girildi · test et" or "{\\1a&H25&\\1c&H80C8FF&}gerekli · tıkla gir",
                icon = "key",
                value = "cfg_subsource",
                keep_open = true,
                actions = { { name = "open_site", icon = "open_in_new", label = "SubSource API docs sayfasını aç" } },
            },
            {
                title = "Anizium oturumu (isteğe bağlı)",
                ass_safe_title = "{\\1c&HFF88CC&}Anizium oturumu (isteğe bağlı)",
                hint = anizium_ok and "özel oturum ayarlı" or "paket varsayılanı etkin",
                ass_safe_hint = anizium_ok and "{\\1a&H00&\\1c&H70EE80&}özel oturum ayarlı" or "{\\1a&H00&\\1c&H70EE80&}giriş yapmadan kullan",
                icon = "key",
                value = "cfg_anizium",
                keep_open = true,
                actions = { { name = "open_site", icon = "open_in_new", label = "Anizium sitesini tarayıcıda aç" } },
            },
            {
                title = "OpenSubtitles API anahtarı gir",
                ass_safe_title = "{\\1c&HFFBA55&}OpenSubtitles API anahtarı gir",
                hint = os_ok and "anahtar girildi · test et" or "v3 anahtarsız aktif",
                ass_safe_hint = os_ok and "{\\1a&H00&\\1c&H70EE80&}anahtar girildi · test et" or "{\\1a&H25&\\1c&HFFBA55&}v3 anahtarsız aktif",
                icon = "key",
                value = "cfg_os",
                keep_open = true,
                actions = { { name = "open_site", icon = "open_in_new", label = "OpenSubtitles geliştirici sayfasını aç" } },
            },
            {
                title = "DNS-over-HTTPS: Cloudflare (önerilen)",
                ass_safe_title = "{\\1c&H60C8FF&}DNS-over-HTTPS: Cloudflare",
                hint = doh_cur == "cloudflare" and "✓ aktif" or "seç",
                icon = doh_cur == "cloudflare" and "radio_button_checked" or "radio_button_unchecked",
                active = doh_cur == "cloudflare",
                value = "doh_cloudflare",
                separator = true,
                keep_open = true,
            },
            {
                title = "DNS-over-HTTPS: Google",
                ass_safe_title = "{\\1c&H60C8FF&}DNS-over-HTTPS: Google",
                hint = doh_cur == "google" and "✓ aktif" or "seç",
                icon = doh_cur == "google" and "radio_button_checked" or "radio_button_unchecked",
                active = doh_cur == "google",
                value = "doh_google",
                keep_open = true,
            },
            {
                title = "DNS-over-HTTPS: Kapalı (sistem DNS)",
                ass_safe_title = "{\\1c&HBBBBCC&}DNS-over-HTTPS: Kapalı",
                hint = doh_cur == "off" and "✓ aktif" or "seç",
                icon = doh_cur == "off" and "radio_button_checked" or "radio_button_unchecked",
                active = doh_cur == "off",
                value = "doh_off",
                keep_open = true,
            },
            {
                title = "HTTP Proxy ayarla",
                ass_safe_title = "{\\1c&HFFD466&}HTTP Proxy ayarla",
                hint = proxy_cur ~= "" and trunc(proxy_cur, 28) or "kapalı",
                icon = "lan",
                value = "cfg_proxy",
                separator = true,
                keep_open = true,
            },
        },
    }

    -- İndirilen / videonun yanındaki yerel Türkçe altyazılar (üzerine gelince 🗑️ sil butonu çıkar)
    local locals = local_tr_subs()
    if #locals > 0 then
        local lhead = string.format("▸ İndirilen Türkçe Altyazılar (%d)", #locals)
        items[#items + 1] = {
            title = lhead,
            ass_safe_title = string.format("{\\b1\\1c&H70EE80&}%s{\\b0}", uosc_escape(lhead)),
            icon = "folder_open",
            bold = true,
            selectable = false,
            separator = true,
        }
        for li, loc in ipairs(locals) do
            local lkey = "local_" .. li
            S.uosc_locals[lkey] = loc.path
            local lcol = loc.active and "70EE80" or "E6ECF5"
            local lhint = loc.active and "✓ AKTİF" or "hazır"
            local lhint_ass = loc.active and "{\\1a&H00&\\b1\\1c&H70EE80&}✓ AKTİF{\\b0}" or "{\\1a&H30&\\1c&HB0C0D0&}hazır"
            items[#items + 1] = {
                title = trunc(loc.name, 62),
                ass_safe_title = string.format(
                    "{\\fscx92\\fscy86\\1c&H%s&}%s\\N{\\fscx76\\fscy72\\1a&H20&\\1c&HD8E0EC&}↳ %s",
                    lcol, uosc_escape(trunc(loc.name, 62)), uosc_escape(trunc(loc.path, 68))
                ),
                hint = lhint,
                ass_safe_hint = lhint_ass,
                icon = loc.active and "check_circle" or "description",
                active = loc.active,
                value = lkey,
                keep_open = true,
                -- Tek ikon: tıklayınca kaydırma/klasör/sil paneli açılır
                -- (alt çubuktaki ↻ butonuna sağ tık da aynı paneli açar)
                actions = {
                    { name = "sub_tools", icon = "tune", label = "Senkron ve altyazı araçları (kaydır, klasör, sil)" },
                },
            }
        end
    end

    local idx = 0
    local others = {}
    for _, p in ipairs(enabled_providers()) do
        local r = S.results[p]
        local label = LABELS[p] or p
        local pcol = PROV_COLORS[p] or "40B8FF"
        if r then
            label = r.label or label
            local list = r.results or {}
            if #list > 0 then
                local head_plain = string.format("▸ %s (%d)", label, r.total or #list)
                items[#items + 1] = {
                    title = head_plain,
                    ass_safe_title = string.format("{\\b1\\1c&H%s&}%s{\\b0}", pcol, uosc_escape(head_plain)),
                    hint = "kaynak",
                    ass_safe_hint = string.format("{\\1a&H45&\\1c&H%s&}%d sonuç", pcol, #list),
                    icon = "subtitles",
                    bold = true,
                    selectable = false,
                    separator = true,
                }
                for _, it in ipairs(list) do
                    if not (S.hide_mt and it.machine) then
                    idx = idx + 1
                    local key = "item_" .. idx
                    S.uosc_items[key] = it
                    local ico = "subtitles"
                    if it.downloaded then ico = "check_circle"
                    elseif it.browser_only then ico = "open_in_browser"
                    elseif it.pack then ico = "inventory_2" end

                    local main_txt = trunc(it.release or it.title or "?", 62)
                    local sub_txt = uosc_item_subline(it)
                    local main_col = it.downloaded and "70EE80" or (it.machine and "C0C8D4" or "F4F6FA")
                    local ass_title = string.format(
                        "{\\fscx92\\fscy86\\1c&H%s&}%s\\N{\\fscx76\\fscy72\\1a&H20&\\1c&HD8E0EC&}↳ %s",
                        main_col, uosc_escape(main_txt), uosc_escape(sub_txt)
                    )
                    local hint_plain, hint_ass = uosc_item_hint(it)

                    local row = {
                        title = main_txt,
                        ass_safe_title = ass_title,
                        hint = hint_plain,
                        ass_safe_hint = hint_ass,
                        icon = ico,
                        active = it.downloaded == true,
                        value = key,
                        keep_open = not o.close_menu_after_download,
                    }
                    local row_actions = {}
                    if it.downloaded and it.downloaded_path and it.downloaded_path ~= "" then
                        row_actions[#row_actions + 1] = { name = "sub_tools", icon = "tune", label = "Senkron ve altyazı araçları (kaydır, klasör, sil)" }
                    end
                    if (it.page and it.page ~= "") or (it.url and it.url ~= "") then
                        row_actions[#row_actions + 1] = { name = "open_page", icon = "open_in_new", label = "Sayfayı tarayıcıda aç" }
                    end
                    if #row_actions > 0 then row.actions = row_actions end
                    items[#items + 1] = row
                    end
                end
            else
                local st = "sonuç yok"
                local ico = "remove_circle_outline"
                local scol = "9999AA"
                if r.status == "error" then
                    st = trunc(r.error or "hata", 55)
                    ico = "error_outline"
                    scol = "6666FF"
                elseif r.status == "skipped" then
                    st = trunc(r.note or "atlandı", 55)
                    ico = "info_outline"
                    scol = "60C0EE"
                end
                local pkey = "prov_" .. p
                S.uosc_providers[pkey] = { provider = p, result = r }
                local orow = {
                    title = label,
                    ass_safe_title = string.format("{\\1c&H%s&}%s", pcol, uosc_escape(label)),
                    hint = st,
                    ass_safe_hint = string.format("{\\1a&H20&\\1c&H%s&}%s", scol, uosc_escape(st)),
                    icon = ico,
                    value = pkey,
                    keep_open = true,
                }
                orow.actions = {}
                if p == "subdl" then
                    orow.actions[#orow.actions + 1] = { name = "configure_key", icon = "key", label = "SubDL API anahtarını gir/değiştir" }
                elseif p == "subsource" then
                    orow.actions[#orow.actions + 1] = { name = "configure_key", icon = "key", label = "SubSource API anahtarını gir/değiştir" }
                elseif p == "anizium" then
                    orow.actions[#orow.actions + 1] = { name = "configure_key", icon = "key", label = "Anizium user-session gir/değiştir" }
                elseif p == "opensubtitles" then
                    orow.actions[#orow.actions + 1] = { name = "configure_key", icon = "key", label = "OpenSubtitles API anahtarını gir/değiştir" }
                end
                if PROVIDER_SITES[p] then
                    orow.actions[#orow.actions + 1] = { name = "open_site", icon = "open_in_new", label = "Siteyi tarayıcıda aç" }
                end
                if #orow.actions == 0 then orow.actions = nil end
                others[#others + 1] = orow
            end
        elseif S.pending[p] then
            items[#items + 1] = {
                title = label,
                ass_safe_title = string.format("{\\b1\\1c&H%s&}▸ %s{\\b0}", pcol, uosc_escape(label)),
                hint = "aranıyor…",
                ass_safe_hint = "{\\1a&H20&\\1c&H60C8FF&}aranıyor…",
                icon = "spinner",
                muted = true,
                selectable = false,
                separator = true,
            }
        end
    end

    if total == 0 and S.running == 0 then
        items[#items + 1] = {
            title = "Sonuç bulunamadı — 'Elle başlık ara' ile farklı ad dene",
            ass_safe_title = "{\\1c&H7088FF&}Sonuç bulunamadı — 'Elle başlık ara' ile farklı ad dene",
            icon = "sentiment_dissatisfied",
            muted = true,
            selectable = false,
            separator = true,
        }
    end
    if #others > 0 then
        local otxt = string.format("Diğer kaynaklar (%d)", #others)
        items[#items + 1] = {
            title = otxt,
            ass_safe_title = "{\\1c&H9AA4B4&}" .. otxt,
            hint = "durum / atlananlar",
            ass_safe_hint = "{\\1a&H35&\\1c&H9AA4B4&}durum / atlananlar",
            icon = "more_horiz",
            muted = true,
            separator = true,
            items = others,
        }
    end

    local out_menu = {
        type = "trsub-menu",
        title = "TR Altyazı — " .. trunc(title, 48),
        footnote = footnote,
        search_style = "on_demand",
        callback = { SCRIPT_NAME, "uosc-cb" },
        items = items,
    }
    return out_menu
end

local function uosc_push_menu(is_open)
    local json = utils.format_json(build_uosc_menu())
    if not json then return end
    mp.commandv("script-message-to", "uosc", is_open and "open-menu" or "update-menu", json)
end

-- test/erişim kancası: sistem kontrolü sonucu gelince menüyü tazelemek için
_G.trsub_refresh_uosc_menu = function()
    local json = utils.format_json(build_uosc_menu())
    if not json then return end
    mp.commandv("script-message-to", "uosc", "update-menu", json)
end

local function uosc_open_manual_search()
    local default = (S.query and S.query.title) or ""
    if S.query and S.query.year then default = default .. " " .. S.query.year end
    if S.query and S.query.episode then
        default = string.format("%s S%02dE%02d", default, tonumber(S.query.season) or 1, tonumber(S.query.episode) or 0)
    end
    local menu = {
        type = "trsub-search",
        title = "Altyazı ara",
        footnote = "Film, dizi veya anime adını yaz · Enter / büyüteç ile ara · Esc: geri",
        search_style = "palette",
        search_debounce = 0,
        search_suggestion = default,
        selected_index = 1,
        on_search = "callback",
        callback = { SCRIPT_NAME, "uosc-search-cb" },
        items = {
            {
                title = "Ara",
                icon = "search",
                value = "manual-search-submit",
                keep_open = true,
                actions = {
                    { name = "submit_search", icon = "search", label = "Yazdığın başlığa göre altyazı ara" },
                },
            },
            {
                title = "Geri",
                icon = "arrow_back",
                value = "manual-search-cancel",
                actions = {
                    { name = "cancel_search", icon = "arrow_back", label = "Aramayı kapat ve sonuçlara dön" },
                },
            },
        },
    }
    S.uosc_search_query = default
    local json = utils.format_json(menu)
    if json then
        S.menu_open = false
        mp.commandv("script-message-to", "uosc", "open-menu", json)
    end
end

render = function()
    if not S.menu_open then return end
    if UOSC_ACTIVE then
        uosc_push_menu(false)
        return
    end
    S.rows = build_rows()
    clamp_sel()
    local fs = tonumber(o.font_size) or 20
    local lines = {}
    local total = 0
    for _, r in ipairs(S.rows) do if r.kind == "item" then total = total + 1 end end
    local status
    if S.running > 0 then
        status = string.format("aranıyor… %d site bekleniyor", S.running)
    else
        status = string.format("%d sonuç", total)
    end
    local title = S.display ~= "" and S.display or (S.media and S.media.filename or "")
    lines[#lines + 1] = string.format("{\\b1}{\\1c&H00D7FF&}TR Altyazı{\\1c&HFFFFFF&}  %s{\\b0}  {\\1c&HAAAAAA&}· %s", ass_escape(trunc(title, 60)), status)
    S.click_lines = {}

    -- görünür pencere
    local maxr = math.max(5, tonumber(o.max_rows) or 14)
    local n = #S.rows
    local first = 1
    if S.sel > 0 and n > maxr then
        first = math.max(1, math.min(S.sel - math.floor(maxr / 2), n - maxr + 1))
    end
    local last = math.min(n, first + maxr - 1)
    if first > 1 then lines[#lines + 1] = "{\\1c&H777777&}   ↑ " .. (first - 1) .. " satır daha" end
    for i = first, last do
        local r = S.rows[i]
        S.click_lines[i] = #lines + 1
        if r.kind == "header" then
            local col = (r.status == "error") and "&H5050FF&" or ((r.status == "skipped" or r.status == "pending" or r.empty) and "&H999999&" or "&HFFB060&")
            lines[#lines + 1] = string.format("{\\b1}{\\1c%s}▸ %s{\\b0}", col, ass_escape(r.text))
        elseif r.kind == "action" then
            local sel = (i == S.sel)
            local col = r.status == "error" and "&H5050FF&" or ((r.status == "skipped") and "&H00B0FF&" or "&H999999&")
            local prefix = sel and "{\\1c&H00D7FF&}➤ " or "{\\1c&HFFFFFF&}   "
            local action = sel and "  ↵ Enter: çözüm/ayar" or ""
            local body = ass_escape(r.text .. action)
            if sel then body = "{\\b1}{\\1c&H00FFFF&}" .. body .. "{\\b0}" else body = "{\\1c" .. col .. "}" .. body end
            lines[#lines + 1] = prefix .. body
        else
            local it = r.item
            local sc = tonumber(it.score) or 0
            local scol = (sc >= 55) and "&H60E060&" or ((sc >= 25) and "&HFFFFFF&" or "&H9A9A9A&")
            local sel = (i == S.sel)
            local prefix = sel and "{\\1c&H00D7FF&}➤ " or "{\\1c&HFFFFFF&}   "
            local body = ass_escape(item_line(it))
            if sel then body = "{\\b1}{\\1c&H00FFFF&}" .. body .. "{\\b0}" else body = "{\\1c&HE0E0E0&}" .. body end
            lines[#lines + 1] = string.format("%s{\\1c%s}%4d{\\1c&HFFFFFF&}  %s", prefix, scol, sc, body)
        end
    end
    if last < n then lines[#lines + 1] = "{\\1c&H777777&}   ↓ " .. (n - last) .. " satır daha" end
    if total == 0 and S.running == 0 then
        lines[#lines + 1] = "{\\1c&H9A9A9A&}Sonuç yok — r: yeniden ara · /: başlığı elle yaz"
    end
    lines[#lines + 1] = "{\\1c&H888888&}Enter: indir · n: sıradaki · [ ]: kaydır · b: geri al · e: gömülü çıkar · O: klasör · h/v: API · d: DNS · p: proxy · Esc: kapat"
    if S.downloading then lines[#lines + 1] = "{\\1c&H00D7FF&}⏳ indiriliyor…" end

    local text = string.format("{\\an7}{\\fs%d}{\\bord1.5}{\\shad0}{\\3c&H000000&}{\\pos(20,20)}", fs) .. table.concat(lines, "\\N")
    ov.data = text
    ov:update()
end

-- ---------------------------------------------------------------------------
-- Yüzen araç şeridi: imlecin üstünde, menü kapanmadan çalışır
-- ---------------------------------------------------------------------------
-- İkonlar ASS çizim (font/glyph sorunu olmadan her yerde görünür)
-- glifler MERKEZE GÖRE yerel koordinatta üretilir, \pos ile taşınır
local function fp(x, y) return string.format("%.1f %.1f", x, y) end

local function arc_pts(r, a0, a1, steps)
    local t = {}
    for i = 0, steps do
        local a = a0 + (a1 - a0) * (i / steps)
        t[#t + 1] = { math.cos(a) * r, math.sin(a) * r }
    end
    return t
end

-- halka dilimi: dış yay + ters iç yay
local function ring(r_out, r_in, a0, a1, steps)
    local pts = arc_pts(r_out, a0, a1, steps)
    local inner = arc_pts(r_in, a1, a0, steps)
    for _, p in ipairs(inner) do pts[#pts + 1] = p end
    return pts
end

-- yönlü ok başı: (px,py) taban, (dx,dy) yön
local function arrow(px, py, dx, dy, s)
    local len = math.sqrt(dx * dx + dy * dy)
    if len < 1e-6 then len = 1 end
    dx, dy = dx / len, dy / len
    local nx, ny = -dy, dx
    return {
        { px + dx * s * 1.05, py + dy * s * 1.05 },
        { px - dx * s * 0.55 + nx * s * 0.92, py - dy * s * 0.55 + ny * s * 0.92 },
        { px - dx * s * 0.55 - nx * s * 0.92, py - dy * s * 0.55 - ny * s * 0.92 },
    }
end

local function rect(x0, y0, x1, y1)
    return { { x0, y0 }, { x1, y0 }, { x1, y1 }, { x0, y1 } }
end

local function glyph(kind, size)
    local r = size / 2
    local g = {}
    if kind == "auto" then              -- ↻↺ eşitle
        local a0, a1 = math.rad(202), math.rad(336)
        g[#g + 1] = ring(r, r * 0.74, a0, a1, 16)
        g[#g + 1] = arrow(math.cos(a1) * r * 0.87, math.sin(a1) * r * 0.87,
                          -math.sin(a1), math.cos(a1), r * 0.52)
        local b0, b1 = math.rad(22), math.rad(156)
        g[#g + 1] = ring(r, r * 0.74, b0, b1, 16)
        g[#g + 1] = arrow(math.cos(b1) * r * 0.87, math.sin(b1) * r * 0.87,
                          -math.sin(b1), math.cos(b1), r * 0.52)
    elseif kind == "undo" then          -- ters yönlü yay ok (geri al)
        local a0, a1 = math.rad(-24), math.rad(196)
        g[#g + 1] = ring(r, r * 0.72, a0, a1, 18)
        g[#g + 1] = arrow(math.cos(a1) * r * 0.86, math.sin(a1) * r * 0.86,
                          -math.sin(a1), math.cos(a1), r * 0.56)
    elseif kind == "minus" then         -- ◀ 0,5 sn geri
        g[#g + 1] = { { -r * 0.75, 0 }, { r * 0.55, -r * 0.82 }, { r * 0.55, r * 0.82 } }
        g[#g + 1] = rect(r * 0.72, -r * 0.86, r * 0.98, r * 0.86)
    elseif kind == "plus" then          -- ▶ 0,5 sn ileri
        g[#g + 1] = { { r * 0.75, 0 }, { -r * 0.55, -r * 0.82 }, { -r * 0.55, r * 0.82 } }
        g[#g + 1] = rect(-r * 0.98, -r * 0.86, -r * 0.72, r * 0.86)
    elseif kind == "big" then           -- ▶▶ 5 sn ileri
        g[#g + 1] = { { r * 0.95, 0 }, { -r * 0.05, -r * 0.82 }, { -r * 0.05, r * 0.82 } }
        g[#g + 1] = { { r * 0.30, 0 }, { -r * 0.70, -r * 0.82 }, { -r * 0.70, r * 0.82 } }
    elseif kind == "big_minus" then     -- ◀◀ 5 sn geri
        g[#g + 1] = { { -r * 0.95, 0 }, { r * 0.05, -r * 0.82 }, { r * 0.05, r * 0.82 } }
        g[#g + 1] = { { -r * 0.30, 0 }, { r * 0.70, -r * 0.82 }, { r * 0.70, r * 0.82 } }
    elseif kind == "restore" then       -- saat: yedeğe dön
        g[#g + 1] = ring(r, r * 0.74, 0, math.pi * 2, 26)
        g[#g + 1] = rect(-r * 0.10, -r * 0.60, r * 0.10, r * 0.06)   -- akrep
        g[#g + 1] = rect(-r * 0.02, -r * 0.10, r * 0.52, r * 0.10)   -- yelkovan
    elseif kind == "folder" then        -- klasör
        -- sekme (klasörün kapağı) + gövde: tek parça, sekme belirgin
        g[#g + 1] = { { -r, -r * 0.12 }, { -r, -r * 0.86 }, { -r * 0.20, -r * 0.86 },
                      { r * 0.10, -r * 0.34 }, { r, -r * 0.34 }, { r, r * 0.82 }, { -r, r * 0.82 } }
    elseif kind == "delete" then        -- çöp kutusu
        g[#g + 1] = rect(-r * 0.92, -r * 0.66, r * 0.92, -r * 0.50)  -- kapak
        g[#g + 1] = rect(-r * 0.26, -r * 0.94, r * 0.26, -r * 0.72)  -- sap
        g[#g + 1] = { { -r * 0.74, -r * 0.42 }, { r * 0.74, -r * 0.42 },
                      { r * 0.58, r * 0.92 }, { -r * 0.58, r * 0.92 } }
    else
        g[#g + 1] = rect(-r * 0.6, -r * 0.6, r * 0.6, r * 0.6)
    end
    local out = {}
    for _, poly in ipairs(g) do
        local seg = { " m " .. fp(poly[1][1], poly[1][2]) .. " l " }
        local rest = {}
        for i = 2, #poly do rest[#rest + 1] = fp(poly[i][1], poly[i][2]) end
        seg[#seg + 1] = table.concat(rest, " ")
        out[#out + 1] = table.concat(seg)
    end
    return table.concat(out)
end

local TOOLS = {
    { key = "auto_sync",        g = "auto",      label = "Otomatik eşitle (Alt+S)", act = "auto" },
    { key = "undo_sync",        g = "undo",      label = "Eşitlemeyi geri al (Alt+Z)", act = "undo" },
    { key = "resync_minus",     g = "minus",     label = "0.5 sn geri",          act = "minus" },
    { key = "resync_plus",      g = "plus",      label = "0.5 sn ileri",         act = "plus" },
    { key = "resync_minus_big", g = "big_minus", label = "5 sn geri",            act = "big_minus" },
    { key = "resync_plus_big",  g = "big",       label = "5 sn ileri",           act = "big" },
    { key = "restore_backup",   g = "restore",   label = "Kaydırmayı geri al",   act = "restore" },
    { key = "open_folder",      g = "folder",    label = "Klasörü aç (O)",       act = "folder" },
    { key = "delete_sub",       g = "delete",    label = "Sil",                  act = "delete" },
}
local TOOL_W, TOOL_H, TOOL_GAP = 64, 42, 8

local function tools_geometry()
    local count = #TOOLS
    local total_w = count * TOOL_W + (count - 1) * TOOL_GAP
    local screen_w = mp.get_property_native("osd-width") or mp.get_property_number("osd-width") or 1280
    local screen_h = mp.get_property_native("osd-height") or mp.get_property_number("osd-height") or 720
    -- Yatay: panel imlecin (dolayısıyla tıklanan butonun) ÜSTÜNE ortalanır,
    -- ama ekran kenarlarından taşmaz.
    local anchor_x = S.tools_anchor_x
    if not anchor_x then
        local mpos = mp.get_property_native("mouse-pos")
        anchor_x = (type(mpos) == "table" and (mpos.x or mpos[1])) or (screen_w / 2)
    end
    local x = math.floor(anchor_x - total_w / 2)
    local max_x = screen_w - total_w - 10
    if x > max_x then x = max_x end
    if x < 10 then x = 10 end
    -- imlecin ÜSTÜNDE: şerit AÇILDIĞI andaki fare y'sine sabitlenir,
    -- aksi halde fareyi takip eder ve imleç hiçbir zaman butona binemez
    local my = S.tools_anchor_y
    if not my then
        local pos = mp.get_property_native("mouse-pos")
        my = (type(pos) == "table" and (pos.y or pos[2])) or (screen_h * 0.5)
    end
    local y = math.floor(my - TOOL_H - 14)   -- imlecin HEMEN üstü
    if y < 10 then y = 10 end                 -- üst kenara çarpınca aşağı kaydır
    return x, y, screen_w, screen_h, total_w
end

tools_hit_test = function(mx, my)
    if not S.tools_open then return nil end
    local x, y = tools_geometry()
    if not my or my < y or my > y + TOOL_H then return nil end
    local i = math.floor((mx - x) / (TOOL_W + TOOL_GAP)) + 1
    local local_x = mx - (x + (i - 1) * (TOOL_W + TOOL_GAP))
    if i >= 1 and i <= #TOOLS and local_x >= 0 and local_x <= TOOL_W then
        return TOOLS[i]
    end
    return nil
end

local function draw_tools(hover_index)
    local x, y = tools_geometry()
    local total_w = #TOOLS * TOOL_W + (#TOOLS - 1) * TOOL_GAP
    local parts = {}

    -- 1) tek parça arka plan (yuvarlak köşesiz, tek poligon)
    local pad = 10
    parts[#parts + 1] = string.format(
        "{\\an7\\pos(%d,%d)\\bord0\\shad0\\1c&H12161C&\\1a&H18&\\p1}m 0 0 l %d 0 %d %d 0 %d{\\p0}",
        x - pad, y - pad, total_w + pad * 2, total_w + pad * 2, TOOL_H + pad * 2, TOOL_H + pad * 2)

    for i, t in ipairs(TOOLS) do
        local bx = x + (i - 1) * (TOOL_W + TOOL_GAP)
        -- 2) seçili/hover buton zemini
        if i == hover_index then
            parts[#parts + 1] = string.format(
                "{\\an7\\pos(%d,%d)\\bord0\\shad0\\1c&H2F4A38&\\1a&H00&\\p1}m 0 0 l %d 0 %d %d 0 %d{\\p0}",
                bx, y, TOOL_W, TOOL_W, TOOL_H, TOOL_H)
        end
        -- 3) ikon (ASS çizim)
        local col = (i == hover_index) and "&H70EE80&" or "&HD8DEE8&"
        parts[#parts + 1] = string.format(
            "{\\an7\\pos(%d,%d)\\bord0\\shad0\\1c%s\\1a&H00&\\p1}%s{\\p0}",
            bx + math.floor(TOOL_W / 2), y + math.floor(TOOL_H / 2), col, glyph(t.g, 22))
    end

    -- 4) fare üstündeki aracın adı: şeridin üstünde küçük etiket
    if hover_index and TOOLS[hover_index] then
        local bx = x + (hover_index - 1) * (TOOL_W + TOOL_GAP)
        local lx = math.min(math.max(bx + TOOL_W / 2, 90), (mp.get_property_native("osd-width") or 1280) - 90)
        parts[#parts + 1] = string.format(
            "{\\an2\\pos(%d,%d)\\bord1.2\\shad0\\3c&H000000&\\1c&HFFFFFF&\\fs17\\b1}%s",
            lx, y - pad - 8, TOOLS[hover_index].label)
    end

    tov.data = table.concat(parts)
    tov:update()
end

local TOOLS_TIMER = nil
close_tools = function()
    S.tools_open = false
    S.tools_path = nil
    S.tools_hover = nil
    S.tools_anchor_y = nil
    S.tools_anchor_x = nil
    if TOOLS_TIMER then TOOLS_TIMER:kill() TOOLS_TIMER = nil end
    if _G.trsub_tools_unbind then _G.trsub_tools_unbind() end
    pcall(function() tov:remove() end)
end

-- İLERİ BİLDİRİM (forward declaration):
-- Bu fonksiyonlar dosyanın ilerisinde (satır ~2600) tanımlanıyor ama araç şeridi
-- ve ↻ butonu onları DAHA ÖNCE çağırıyor. `local function` ile tanımlandıkları
-- için o noktada nil oluyorlardı -> sol tık/eşitle butonu Lua hatası veriyordu.
local sync_active_subtitle, undo_sync_subtitle
-- resync_subtitle (satır 718) ve restore_backup (satır 2230) global tanımlı,
-- ileri bildirim gerekmiyor.

local function run_tool(t)
    local p = S.tools_path or active_sub_path()
    local step = tonumber(o.resync_step) or 0.5
    if t.act == "auto" then sync_active_subtitle()
    elseif t.act == "undo" then undo_sync_subtitle()
    elseif t.act == "plus" then resync_subtitle(p, step)
    elseif t.act == "minus" then resync_subtitle(p, -step)
    elseif t.act == "big" then resync_subtitle(p, step * 10)
    elseif t.act == "big_minus" then resync_subtitle(p, -step * 10)
    elseif t.act == "restore" then restore_backup(p)
    elseif t.act == "folder" then open_folder(p)
    elseif t.act == "delete" then delete_subtitle_file(p, nil) close_tools()
    end
end

-- şerit açıkken fare hareketini izle (hover + tıklama)
local function tools_pointer_watcher()
    if not S.tools_open then return end
    local pos = mp.get_property_native("mouse-pos")
    if type(pos) == "table" then
        local mx, my = pos.x or pos[1], pos.y or pos[2]
        local hit = tools_hit_test(mx, my)
        local idx = nil
        if hit then
            for i, t in ipairs(TOOLS) do if t == hit then idx = i end end
        end
        if idx ~= S.tools_hover then
            S.tools_hover = idx
            draw_tools(idx)
        end
    end
end

local TOOL_KEYS = {}
function unbind_tool_keys()
    for _, n in ipairs(TOOL_KEYS) do pcall(mp.remove_key_binding, n) end
    TOOL_KEYS = {}
end
_G.trsub_tools_unbind = unbind_tool_keys

local function bind_tool_keys()
    unbind_tool_keys()
    local function add(key, name, fn)
        mp.add_forced_key_binding(key, "trsub-t-" .. name, fn)
        TOOL_KEYS[#TOOL_KEYS + 1] = "trsub-t-" .. name
    end
    add("MBTN_LEFT", "click", function()
        local pos = mp.get_property_native("mouse-pos")
        if type(pos) ~= "table" then return end
        local hit = tools_hit_test(pos.x or pos[1], pos.y or pos[2])
        if hit then run_tool(hit) else close_tools() end
    end)
    add("MBTN_RIGHT", "rclick", function() close_tools() end)
    add("ESC", "esc", function() close_tools() end)
    -- klavye ile de erişim: 1..9 sıradaki aracı çalıştırır
    for i = 1, #TOOLS do
        add(tostring(i), "k" .. i, function()
            local t = TOOLS[i]
            if t then run_tool(t) end
        end)
    end
    add("e", "e", function() run_tool(TOOLS[1]) end)
end

open_tools = function(path)
    if S.tools_open then close_tools() return end
    -- uosc menüsü açıksa kapat: şerit menünün ÜSTÜNDE tek başına görünsün
    if UOSC_ACTIVE then
        pcall(mp.commandv, "script-message-to", "uosc", "close-menu", "trsub-menu")
        S.menu_open = false
    end
    S.tools_path = path
    S.tools_open = true
    S.tools_hover = nil
    -- açılış anındaki fare y'si: şerit buraya sabitlenir (imlecin üstünde)
    local pos = mp.get_property_native("mouse-pos")
    if type(pos) == "table" then
        S.tools_anchor_y = pos.y or pos[2]
        S.tools_anchor_x = pos.x or pos[1]
    else
        S.tools_anchor_y = nil
        S.tools_anchor_x = nil
    end
    draw_tools(nil)
    bind_tool_keys()
    if not TOOLS_TIMER then
        TOOLS_TIMER = mp.add_periodic_timer(0.08, tools_pointer_watcher)
    end
end
_G.trsub_tools = open_tools
_G.trsub_tools_close = close_tools

-- ---------------------------------------------------------------------------
-- Alt kontrol çubuğundaki ↻ butonu (uosc/elements/TrsubToolsButton.lua)
--   sol tık  -> trsub-sync-toggle : otomatik eşitle
--   sağ tık  -> trsub-tools-open  : imlecin hemen üstünde araç panelini aç
-- ---------------------------------------------------------------------------
mp.register_script_message("trsub-sync-toggle", function()
    sync_active_subtitle()
end)
mp.register_script_message("trsub-tools-open", function()
    -- panel zaten açıksa kapat (butona tekrar sağ tıklama)
    if S.tools_open then close_tools() return end
    local p = active_sub_path()
    if not p then p = S.downloaded_files and S.downloaded_files[#S.downloaded_files] end
    if not p then
        osd("Araçlar için önce bir altyazı gerekiyor (indir ya da dosya seç)", 4)
        return
    end
    open_tools(p)
end)
-- test kancaları: şerit geometrisi (sabitlenme) ve buton x'i
_G.trsub_tools__geometry_snapshot = function()
    local gx, gy, sw, sh, tw = tools_geometry()
    return { x = gx, y = gy, screen_w = sw, screen_h = sh, total_w = tw }
end
_G.trsub_tools__button_x = function(i)
    local gx = tools_geometry()
    return gx + (i - 1) * (TOOL_W + TOOL_GAP)
end

local function move(delta)
    local idx = selectable_indices()
    if #idx == 0 then return end
    local cur = 1
    for k, i in ipairs(idx) do if i == S.sel then cur = k break end end
    cur = math.max(1, math.min(#idx, cur + delta))
    remember_selection(idx[cur])
    render()
end

local KEYS = {}
local function bind_menu_keys()
    local function add(key, name, fn, opts)
        mp.add_forced_key_binding(key, "trsub-m-" .. name, fn, opts)
        KEYS[#KEYS + 1] = "trsub-m-" .. name
    end
    add("UP", "up", function() move(-1) end, { repeatable = true })
    add("DOWN", "down", function() move(1) end, { repeatable = true })
    add("k", "k", function() move(-1) end, { repeatable = true })
    add("j", "j", function() move(1) end, { repeatable = true })
    add("WHEEL_UP", "wup", function() move(-1) end)
    add("WHEEL_DOWN", "wdown", function() move(1) end)
    add("PGUP", "pgup", function() move(-(tonumber(o.max_rows) or 14)) end, { repeatable = true })
    add("PGDWN", "pgdn", function() move(tonumber(o.max_rows) or 14) end, { repeatable = true })
    add("HOME", "home", function() move(-100000) end)
    add("END", "end", function() move(100000) end)
    add("MBTN_RIGHT", "rclick", function()
        -- Şerit açıksa sağ tık onu kapatır.
        if S.tools_open then close_tools() return end
        -- Menü açıkken sağ tıka DOKUNMA: uosc'nin menü kapanma animasyonu
        -- varken buradan close_menu()+open_tools() çağırmak arayüzü
        -- kilitliyordu (iki overlay + zorunlu tuş bağlamaları çakışıyordu).
        -- Araç şeridi menüden açılır: Diğer işlemler → Altyazı araçları.
    end)
    add("MBTN_LEFT", "mouse", function()
        local pos = mp.get_property_native("mouse-pos")
        local mx = type(pos) == "table" and (pos.x or pos[1]) or nil
        local y = type(pos) == "table" and (pos.y or pos[2]) or nil
        if not y then return end
        -- önce yüzen şeride çarptı mı?
        if S.tools_open then
            local hit = tools_hit_test(mx, y)
            if hit then run_tool(hit) return end
            -- şeridin dışına tıklandıysa kapat
            close_tools()
        end
        local line_height = (tonumber(o.font_size) or 20) * 1.35
        for row_index, line_index in pairs(S.click_lines or {}) do
            local top = 20 + (line_index - 1) * line_height
            if y >= top and y < top + line_height then
                local row = S.rows[row_index]
                if row and (row.kind == "item" or row.kind == "action") then
                    remember_selection(row_index)
                    render()
                    if row.kind == "action" then _G.trsub_download_selected() end
                end
                return
            end
        end
    end)
    add("ENTER", "enter", function() _G.trsub_download_selected() end)
    add("KP_ENTER", "kpenter", function() _G.trsub_download_selected() end)
    add("h", "subdl-key", function() _G.trsub_config_subdl() end)
    add("v", "opensubtitles-key", function() _G.trsub_config_opensubtitles() end)
    add("d", "doh-dns", function() _G.trsub_config_dns() end)
    add("p", "proxy", function() _G.trsub_config_proxy() end)
    add("o", "open", function() _G.trsub_open_selected() end)
    add("a", "best", function() _G.trsub_download_best(false) end)
    add("n", "next", function() _G.trsub_try_next() end)
    add("[", "resync-dn", function() resync_active("minus") end)
    add("]", "resync-up", function() resync_active("plus") end)
    add("{", "resync-dn-big", function() resync_active("big_minus") end)
    add("}", "resync-up-big", function() resync_active("big") end)
    add("b", "restore", function() _G.trsub_restore_backup(active_sub_path()) end)
    add("O", "folder", function() open_folder(active_sub_path() or (S.media and S.media.dir) or CACHE_DIR) end)
    add("e", "extract", function() _G.trsub_extract_embedded() end)
    add("r", "research", function() _G.trsub_start_search(true) end)
    add("/", "manual", function() _G.trsub_manual_search() end)
    add("ESC", "esc", function()
        if S.tools_open then close_tools() return end
        _G.trsub_close_menu()
    end)
    add("q", "q", function() _G.trsub_close_menu() end)
end
local function unbind_menu_keys()
    for _, n in ipairs(KEYS) do mp.remove_key_binding(n) end
    KEYS = {}
end

close_menu = function()
    if not S.menu_open then return end
    S.menu_open = false
    if UOSC_ACTIVE then
        mp.commandv("script-message-to", "uosc", "close-menu", "trsub-menu")
        return
    end
    unbind_menu_keys()
    ov:remove()
end
_G.trsub_close_menu = close_menu

local function open_menu()
    if UOSC_ACTIVE then
        local was_open = S.menu_open
        S.menu_open = true
        uosc_push_menu(not was_open)
        return
    end
    if S.menu_open then render() return end
    S.menu_open = true
    bind_menu_keys()
    render()
end

-- Açık menüyü yerinde tazele (uosc varsa update-menu, yoksa ASS yeniden çiz)
function refresh_open_menu()
    if not S.menu_open then return end
    if UOSC_ACTIVE then
        if _G.trsub_refresh_uosc_menu then _G.trsub_refresh_uosc_menu() end
    else
        render()
    end
end

-- Sistem kontrolünü çalıştır (cmd=diagnose) -----------------------------
-- Sahne işaretleri: yükle / ekle / sil / atla --------------------------
local function refresh_marks(cb)
    local vpath = mp.get_property("path") or ""
    if vpath == "" or vpath:match("^%a[%w+.-]*://") then
        S.marks = {}
    S.history_list = {}
    S.history_total = 0
    S.favorites = {}
    S.sync_stage = nil
    S.sync_started = nil
    S.sync_last = nil
        if cb then cb(false) end
        return
    end
    run_backend({ cmd = "bookmarks", action = "list", video_path = vpath }, function(data)
        if data and data.ok then S.marks = data.marks or {} end
        if cb then cb(true) end
    end)
end

local function mark_add()
    local vpath = mp.get_property("path") or ""
    if vpath == "" or vpath:match("^%a[%w+.-]*://") then
        osd("İşaret için yerel bir video dosyası açık olmalı", 4)
        return
    end
    local t = mp.get_property_number("time-pos")
    if not t or t <= 0 then osd("İşaretlemek için video oynuyor olmalı", 3) return end
    run_backend({ cmd = "bookmarks", action = "add", time = t, video_path = vpath }, function(data, err)
        if not data or not data.ok then
            osd("İşaret eklenemedi: " .. trunc(tostring(err or (data and data.error) or "?"), 70), 5)
            return
        end
        S.marks = data.marks or {}
        if data.already then
            osd("Bu saniyede zaten bir işaret var", 3)
        else
            osd(string.format("★ İşaret eklendi: %s", tostring((data.added or {}).label or "")), 3)
        end
        if S.menu_open and UOSC_ACTIVE and _G.trsub_refresh_uosc_menu then _G.trsub_refresh_uosc_menu() end
    end)
end

local function mark_goto(sec)
    sec = tonumber(sec)
    if not sec then return end
    mp.commandv("seek", tostring(sec), "absolute+exact")
    osd(string.format("→ %s", os.date("!%H:%M:%S", math.floor(sec))), 2)
end

local function mark_remove(sec)
    local vpath = mp.get_property("path") or ""
    run_backend({ cmd = "bookmarks", action = "remove", time = sec, video_path = vpath }, function(data)
        if data and data.ok then
            S.marks = data.marks or {}
            osd("İşaret silindi", 3)
            if S.menu_open and UOSC_ACTIVE and _G.trsub_refresh_uosc_menu then _G.trsub_refresh_uosc_menu() end
        end
    end)
end

local function mark_clear()
    local vpath = mp.get_property("path") or ""
    run_backend({ cmd = "bookmarks", action = "clear", video_path = vpath }, function(data)
        if data and data.ok then
            S.marks = {}
            osd("Tüm işaretler silindi", 3)
            if S.menu_open and UOSC_ACTIVE and _G.trsub_refresh_uosc_menu then _G.trsub_refresh_uosc_menu() end
        end
    end)
end

_G.trsub_mark_add = mark_add
_G.trsub_refresh_marks = refresh_marks

local function run_syscheck(cb)
    if S.sys_running then return end
    S.sys_running = true
    local gen = S.gen
    run_backend({ cmd = "diagnose" }, function(data, err)
        S.sys_running = false
        if gen ~= S.gen then return end
        if not data then
            osd("Sistem kontrolü çalıştırılamadı: " .. trunc(tostring(err), 80), 6)
            if cb then cb(false) end
            return
        end
        S.sys_report = data
        local n = 0
        for _, c in ipairs(data.checks or {}) do
            if c.state == "fail" then n = n + 1 end
        end
        osd(string.format("Sistem kontrolü: %s%s", tostring(data.summary or ""),
            n > 0 and "  (satırlara tıkla: ayrıntı)" or ""), 6)
        -- uosc menüsü açıksa İÇERİĞİ tazele, yoksa trsub'un kendi ASS menüsünü çiz
        refresh_open_menu()
        if cb then cb(true) end
    end)
end
_G.trsub_run_syscheck = run_syscheck

mp.register_script_message("uosc-cb", function(raw)
    local ev = utils.parse_json(raw or "")
    if type(ev) ~= "table" then return end
    if ev.type == "close" then
        S.menu_open = false
        return
    elseif ev.type == "back" then
        close_menu()
        return
    end
    if ev.type == "activate" then
        local val = ev.value
        if val == "best" then
            _G.trsub_download_best(false)
        elseif val == "try_next" then
            _G.trsub_try_next()
        elseif val == "verify" then
            _G.trsub_start_search(true, S.last_title_override, true)
        elseif val == "research" then
            S.display = ""
            _G.trsub_start_search(true, S.last_title_override)
        elseif val == "manual" then
            uosc_open_manual_search()
        elseif val == "cfg_subdl" then
            if ev.action == "open_site" then open_url("https://subdl.com/panel/api") else _G.trsub_config_subdl() end
        elseif val == "cfg_altyazidb_api" then
            if ev.action == "open_site" then open_url("https://altyazidb.com/profil") else _G.trsub_config_altyazidb_api() end
        elseif val == "cfg_subsource" then
            if ev.action == "open_site" then open_url("https://subsource.net/api-docs") else _G.trsub_config_subsource() end
        elseif val == "cfg_anizium" then
            if ev.action == "open_site" then open_url("https://x.anizium.co") else _G.trsub_config_anizium() end
        elseif val == "cfg_os" then
            if ev.action == "open_site" then open_url("https://www.opensubtitles.com/consumers") else _G.trsub_config_opensubtitles() end
        elseif val == "cfg_proxy" then
            _G.trsub_config_proxy()
        elseif val == "open_subs_folder" then
            local dl = S.downloaded_files or {}
            local p = dl[#dl]
            if not p and S.media and S.media.dir and S.media.dir ~= "" then p = S.media.dir end
            open_folder(p or CACHE_DIR)
        elseif val == "extract_embedded" then
            extract_embedded_sub()
        elseif val == "toggle_mt" then
            S.hide_mt = not S.hide_mt
            S.notice = S.hide_mt and "Makine çevirileri gizlendi (MT)" or "Makine çevirileri gösteriliyor"
            osd(S.notice, 4)
            render()
        elseif val == "syscheck" or val == "sys_rerun" then
            -- menü açık kalsın: sonuç gelince içerik yerinde tazelenir
            run_syscheck()
        elseif type(val) == "string" and val:match("^mark_goto_%d+$") then
            local i = tonumber(val:match("(%d+)$")) or 0
            local m = (S.marks or {})[i]
            if not m then
                refresh_marks(function()
                    m = (S.marks or {})[i]
                    if m then mark_goto(m.time) end
                end)
            else
                if ev.action == "delete" then
                    mark_remove(m.time)
                else
                    mark_goto(m.time)
                end
            end
        elseif val == "history" then
            refresh_history()
        elseif val == "fav_add" or val == "fav_remove" then
            local cur = mp.get_property("path") or ""
            if cur == "" then
                osd("Favori için açık bir video yok", 3)
            else
                local act = (val == "fav_add") and "favorite_add" or "favorite_remove"
                run_backend({ cmd = "history", action = act, video_path = cur,
                              title = mp.get_property("media-title") or "" }, function(data, err)
                    if not data or not data.ok then
                        osd("Favori kaydedilemedi: " .. trunc(tostring((data and data.error) or err), 90), 6)
                        return
                    end
                    if data.already then
                        osd("Bu video zaten favorilerde", 3)
                    else
                        osd(act == "favorite_add" and "★ Favorilere eklendi" or "Favorilerden çıkarıldı", 3)
                    end
                    refresh_history()
                end, true)
            end
        elseif type(val) == "string" and val:match("^resume_%d+$") then
            local idx = tonumber(val:match("(%d+)$"))
            local h = (S.history_list or {})[idx]
            if not h or not h.video or h.video == "" then
                osd("Bu kayıt için video yolu yok", 3)
            else
                osd("▶ " .. tostring(h.title or "") .. " — kaldığın yerden", 3)
                mp.commandv("loadfile", h.video, "replace")
            end
        elseif val == "nextepisode" then
            -- ilk tık: bildir, ikinci tık: oynat
            play_next_episode(_G.trsub_next_pending ~= nil)
        elseif val == "next_episode" then
            play_next_episode(_G.trsub_next_pending ~= nil)
        elseif val == "auto_next_toggle" then
            local cur = tostring(o.auto_next_episode or "no")
            local nxt = (cur == "yes") and "no" or "yes"
            o.auto_next_episode = nxt
            if _G.trsub_save_option then _G.trsub_save_option("auto_next_episode", nxt) end
            osd("Otomatik sonraki bölüm: " .. (nxt == "yes" and "AÇIK" or "kapalı"), 3)
            refresh_open_menu()
        elseif val == "sub_size" then
            local cur = mp.get_property_number("sub-font-size") or 42
            local nxt = (ev.action == "dec") and math.max(20, cur - 4) or math.min(120, cur + 4)
            mp.set_property_number("sub-font-size", nxt)
            osd(string.format("Altyazı boyutu: %d", math.floor(nxt + 0.5)), 2)
            refresh_open_menu()
        elseif val == "sub_pos" then
            local cur = mp.get_property_number("sub-pos") or 95
            local nxt = (ev.action == "down") and math.min(100, cur + 5) or math.max(20, cur - 5)
            mp.set_property_number("sub-pos", nxt)
            osd(string.format("Altyazı konumu: %d%%", math.floor(nxt + 0.5)), 2)
            refresh_open_menu()
        elseif val == "sub_border" then
            local cur = mp.get_property_number("sub-border-size") or 2.0
            local nxt = (ev.action == "dec") and math.max(0, cur - 0.5) or math.min(8, cur + 0.5)
            mp.set_property_number("sub-border-size", nxt)
            mp.set_property_number("sub-shadow-offset", nxt)
            osd(string.format("Kenarlık: %.1f", nxt), 2)
            refresh_open_menu()
        elseif val == "sub_color_white" then
            mp.set_property("sub-color", "#FFFFFFFF")
            mp.set_property("sub-border-color", "#FF000000")
            osd("Altyazı rengi: beyaz", 2)
        elseif val == "sub_color_yellow" then
            mp.set_property("sub-color", "#FFFF00FF")
            mp.set_property("sub-border-color", "#FF000000")
            osd("Altyazı rengi: sarı", 2)
        elseif val == "sub_ass_keep" then
            local cur = tostring(mp.get_property("sub-ass-override") or "yes")
            local nxt = (cur == "no" or cur == "scale") and "force" or "no"
            mp.set_property("sub-ass-override", nxt)
            osd(nxt == "no" and "ASS stilleri KORUNUYOR" or "ASS stilleri eziliyor (force)", 3)
            refresh_open_menu()
        elseif val == "subappearance" then
            -- satıra tıklama: ASS korumasını çevir (en çok istenen ayar)
            local cur = tostring(mp.get_property("sub-ass-override") or "yes")
            mp.set_property("sub-ass-override", (cur == "no") and "force" or "no")
            refresh_open_menu()
        elseif val == "night_toggle" then
            local af = tostring(mp.get_property("af") or "")
            if af:find("acompressor", 1, true) then
                mp.set_property("af", "")
                osd("Gece sesi kapatıldı", 2)
            else
                mp.set_property("af", NIGHT_CHAIN)
                osd("Gece sesi açıldı (diyalog yükseltildi)", 3)
            end
            refresh_open_menu()
        elseif val == "night_off" then
            mp.set_property("af", "")
            osd("Ses filtresi kaldırıldı — orijinal ses", 2)
            refresh_open_menu()
        elseif val == "nightsound" then
            local af = tostring(mp.get_property("af") or "")
            if af:find("acompressor", 1, true) then
                mp.set_property("af", "")
                osd("Gece sesi kapatıldı", 2)
            else
                mp.set_property("af", NIGHT_CHAIN)
                osd("Gece sesi açıldı", 3)
            end
            refresh_open_menu()
        elseif type(val) == "string" and val:match("^view_") then
            local prof = val:sub(6)
            mp.commandv("script-message-to", "crop_stretch", "view_profile", prof)
            osd("Görüntü profili: " .. prof, 2)
            refresh_open_menu()
        elseif val == "viewprofiles" then
            mp.commandv("script-message-to", "crop_stretch", "view_profile_cycle")
            refresh_open_menu()
        elseif type(val) == "string" and val:match("^dual_pick_%d+$") then
            local sid = tonumber(val:match("(%d+)$"))
            if sid then
                mp.set_property_number("secondary-sid", sid)
                local lab = "-"
                for _, t in ipairs(mp.get_property_native("track-list") or {}) do
                    if t.id == sid then lab = tostring(t.lang or "?") end
                end
                osd("İkincil altyazı: " .. lab, 3)
            end
            refresh_open_menu()
        elseif val == "dual_off" then
            mp.set_property_number("secondary-sid", 0)
            mp.set_property("secondary-sub-visibility", "no")
            osd("İki altyazı gösterimi kapatıldı", 3)
            refresh_open_menu()
        elseif val == "intro_skip_now" then
            mp.commandv("script-message-to", "sponsorblock", "sb-skip-next")
            osd("Sıradaki atlanabilir bölüme atlanıyor…", 3)
        elseif val == "intro" then
            mp.commandv("script-message-to", "sponsorblock", "sb-skip-next")
            osd("Sıradaki atlanabilir bölüme atlanıyor…", 3)
        elseif val == "syncstatus" or val == "sync_start" then
            sync_active_subtitle()
            -- menü açık kalsın: aşama/süre satırları tazelensin
            if S.menu_open and UOSC_ACTIVE and _G.trsub_refresh_uosc_menu then _G.trsub_refresh_uosc_menu() end
        elseif val == "sync_cancel" then
            if S.syncing then sync_active_subtitle() end   -- ikinci basış = iptal
        elseif val == "sync_undo" then
            undo_sync_subtitle()
        elseif val == "sync_info" then
            -- bilgi satırı: tıklama bir şey yapmaz (kilitlenme yok)
        elseif val == "mark_add" then
            mark_add()
        elseif val == "mark_clear" then
            mark_clear()
        elseif val == "bookmarks" then
            -- satıra tıklama = hızlı işaretleme (klavyeden Alt+B ile aynı)
            mark_add()
        elseif val == "sys_info" then
            -- ayrıntı satırına tıklama: yol/öneri bilgisini OSD'de göster
            -- (uosc menü satırında yalnızca kısa durum metni sığıyor)
            local idx = tonumber(ev.index) or 0
            local checks = (S.sys_report and S.sys_report.checks) or {}
            local picked = checks[idx + 1] or checks[idx]
            if picked then
                local msg = tostring(picked.name or "")
                if picked.detail and picked.detail ~= "" then msg = msg .. ": " .. tostring(picked.detail) end
                if picked.hint and picked.hint ~= "" then msg = msg .. " — " .. tostring(picked.hint) end
                osd(trunc(msg, 180), 8)
            end
        elseif val == "open_log" then
            if utils.file_info and utils.file_info(LOG_PATH) then
                open_url(LOG_PATH)
                osd("Log dosyası açılıyor: " .. trunc(LOG_PATH, 60), 4)
            else
                osd("Log dosyası henüz yok: " .. trunc(LOG_PATH, 60), 5)
            end
        elseif type(val) == "string" and val:match("^tool_") then
            local p = S.tools_path or active_sub_path()
            local step = tonumber(o.resync_step) or 0.5
            if val == "tool_auto_sync" then
                sync_active_subtitle()
            elseif val == "tool_undo_sync" then
                undo_sync_subtitle()
            elseif val == "tool_resync_plus" then
                resync_subtitle(p, step)
            elseif val == "tool_resync_minus" then
                resync_subtitle(p, -step)
            elseif val == "tool_resync_plus_big" then
                resync_subtitle(p, step * 10)
            elseif val == "tool_resync_minus_big" then
                resync_subtitle(p, -step * 10)
            elseif val == "tool_restore_backup" then
                restore_backup(p)
            elseif val == "tool_open_folder" then
                open_folder(p)
            elseif val == "tool_delete_sub" then
                delete_subtitle_file(p, nil)
            end
        elseif val == "tools_bar" then
            -- satırın kendisine veya sağdaki "tune" ikonuna tıklama: aynı panel
            local ap = S.tools_path or active_sub_path()
            if not ap then ap = S.downloaded_files and S.downloaded_files[#S.downloaded_files] end
            if not ap then
                osd("Araçlar için önce bir altyazı gerekiyor (indir ya da dosya seç)", 4)
            elseif S.tools_open then
                close_tools()
            else
                open_tools(ap)
            end
        elseif val == "resync_menu" then
            if ev.action == "resync_plus" then resync_active("plus")
            elseif ev.action == "resync_minus" then resync_active("minus")
            elseif ev.action == "resync_plus_big" then resync_active("big")
            elseif ev.action == "resync_minus_big" then resync_active("big_minus")
            end
        elseif val == "doh_cloudflare" then
            save_setting("dns_over_https", "cloudflare", "DNS-over-HTTPS (Cloudflare)")
        elseif val == "doh_google" then
            save_setting("dns_over_https", "google", "DNS-over-HTTPS (Google)")
        elseif val == "doh_off" then
            save_setting("dns_over_https", "off", "DNS-over-HTTPS (Kapalı)")
        elseif type(val) == "string" and S.uosc_providers[val] then
            local info = S.uosc_providers[val]
            if ev.action == "open_site" and PROVIDER_SITES[info.provider] then
                open_url(PROVIDER_SITES[info.provider])
            elseif ev.action == "configure_key" and info.provider == "subdl" then
                _G.trsub_config_subdl()
            elseif ev.action == "configure_key" and info.provider == "subsource" then
                _G.trsub_config_subsource()
            elseif ev.action == "configure_key" and info.provider == "anizium" then
                _G.trsub_config_anizium()
            elseif ev.action == "configure_key" and info.provider == "opensubtitles" then
                _G.trsub_config_opensubtitles()
            else
                provider_action(info.provider, info.result)
            end
        elseif type(val) == "string" and S.uosc_locals[val] then
            local p = S.uosc_locals[val]
            if ev.action == "sub_tools" then
                open_tools(p)
            elseif ev.action == "delete_sub" then
                delete_subtitle_file(p, nil)
            elseif ev.action == "restore_backup" then
                restore_backup(p)
            elseif ev.action == "open_folder" then
                open_folder(p)
            elseif ev.action == "resync_plus" then
                resync_subtitle(p, tonumber(o.resync_step) or 0.5)
            elseif ev.action == "resync_minus" then
                resync_subtitle(p, -(tonumber(o.resync_step) or 0.5))
            elseif ev.action == "resync_plus_big" then
                resync_subtitle(p, (tonumber(o.resync_step) or 0.5) * 10)
            elseif ev.action == "resync_minus_big" then
                resync_subtitle(p, -(tonumber(o.resync_step) or 0.5) * 10)
            else
                select_local_sub(p)
            end
        elseif type(val) == "string" and S.uosc_items[val] then
            local it = S.uosc_items[val]
            if ev.action == "sub_tools" and it.downloaded_path then
                open_tools(it.downloaded_path)
            elseif ev.action == "delete_sub" and it.downloaded_path then
                delete_subtitle_file(it.downloaded_path, it)
            elseif ev.action == "restore_backup" and it.downloaded_path then
                restore_backup(it.downloaded_path)
            elseif ev.action == "open_folder" and it.downloaded_path then
                open_folder(it.downloaded_path)
            elseif ev.action == "resync_plus" and it.downloaded_path then
                resync_subtitle(it.downloaded_path, tonumber(o.resync_step) or 0.5)
            elseif ev.action == "resync_minus" and it.downloaded_path then
                resync_subtitle(it.downloaded_path, -(tonumber(o.resync_step) or 0.5))
            elseif ev.action == "open_page" then
                open_url(it.page or it.url)
            else
                _G.trsub_download_item(it, false)
            end
        end
    end
end)

mp.register_script_message("uosc-search-cb", function(raw)
    local ev = utils.parse_json(raw or "")
    if type(ev) ~= "table" then return end
    if ev.type == "search" then
        -- search_debounce=0 sends every keystroke (including trailing spaces).
        -- Never auto-submit on query equality; Enter activates selected item #1.
        S.uosc_search_query = tostring(ev.query or "")
    elseif ev.type == "activate" and ev.value == "manual-search-submit" then
        local q = tostring(S.uosc_search_query or ""):gsub("^%s+", ""):gsub("%s+$", "")
        if q == "" then
            S.notice = "Arama başlığı boş; önce bir ad yazın."
            osd(S.notice, 4)
            return
        end
        S.display = ""
        S.notice = "Elle arama başlatıldı: " .. trunc(q, 48)
        _G.trsub_start_search(true, q, false, true)
        open_menu()
    elseif ev.type == "activate" and ev.value == "manual-search-cancel" or ev.type == "close" or ev.type == "back" then
        open_menu()
    end
end)

mp.register_script_message("uosc-setting-cb", function(raw)
    local ev = utils.parse_json(raw or "")
    if type(ev) ~= "table" then return end
    local pr = S.uosc_prompt
    if not pr then return end
    if ev.type == "search" then
        -- Captures typed/pasted text without persisting until explicit button click or Enter.
        pr.query = tostring(ev.query or "")
    elseif ev.type == "activate" and ev.value == "setting-save" then
        S.uosc_prompt = nil
        validate_and_save(pr.name, pr.query or "", pr.label)
        open_menu()
    elseif ev.type == "activate" and ev.value == "setting-cancel" or ev.type == "close" or ev.type == "back" then
        S.uosc_prompt = nil
        open_menu()
    end
end)

-- ---------------------------------------------------------------------------
-- indirme
-- ---------------------------------------------------------------------------
-- Sıradaki (henüz denenmemiş) en iyi sonucu indirir. İndirme başarısız olursa
-- otomatik olarak bir sonrakine geçer; hepsi tükenirse durur.
local function next_candidate(avoid)
    local tried = S.tried or {}
    local best
    for _, it in ipairs(all_items()) do
        local key = tostring(it.provider) .. "|" .. tostring(it.id or it.release)
        if not tried[key] and not it.browser_only and not it.downloaded then
            if not avoid or key ~= avoid then
                if not best or (it.score or 0) > (best.score or 0) then best = it end
            end
        end
    end
    return best
end

_G.trsub_try_next = function()
    S.tried = S.tried or {}
    local it = next_candidate()
    if not it then
        osd("Denenecek başka sonuç kalmadı", 4)
        return
    end
    S.tried[tostring(it.provider) .. "|" .. tostring(it.id or it.release)] = true
    download_item(it, true)
end


function resync_active(direction)
    local path = active_sub_path()
    if not path then osd("Kaydırılacak altyazı yok — önce indir/yükle", 4) return end
    local step = tonumber(o.resync_step) or 0.5
    if direction == "big" or direction == "big_minus" then step = step * 10 end
    if direction == "minus" or direction == "big_minus" then step = -step end
    resync_subtitle(path, step)
end
-- Kaydırmayı geri al: .bak dosyasını yerine koy
function restore_backup(path)
    if not path or path == "" then return end
    run_backend({ cmd = "restore_backup", path = path }, function(data, err)
        if not data or not data.ok then
            osd("Geri alınamadı: " .. trunc((data and data.error) or err or "?", 90), 6)
            return
        end
        local np = norm_path(path)
        for _, t in ipairs(mp.get_property_native("track-list") or {}) do
            if t.type == "sub" and t.external and t["external-filename"] and norm_path(t["external-filename"]) == np then
                pcall(mp.commandv, "sub-remove", tostring(t.id))
            end
        end
        load_sub(path, "[trsub] " .. trunc(path_basename(path), 40), "tr")
        osd("↩ Altyazı yedekten geri yüklendi (kaydırma iptal)", 4)
        render()
    end, false)
end
_G.trsub_restore_backup = restore_backup

local function download_item(it, auto)
    if not it then return end
    if it.browser_only then return open_url(it.page or it.url) end
    if S.downloading then osd("Zaten bir indirme sürüyor…", 2) return end
    S.downloading = true
    local gen = S.gen
    local label = it.label or LABELS[it.provider] or it.provider or "?"
    osd("İndiriliyor: [" .. label .. "] " .. trunc(it.release or "", 50), 10)
    render()
    run_backend({ cmd = "download", item = it, media = S.media }, function(data, err)
        S.downloading = false
        if gen ~= S.gen then return end
        if not data or not data.ok then
            local e = (data and data.error) or err or "bilinmeyen hata"
            log("indirme hatası [" .. label .. "]: " .. e)
            if auto then
                osd("İndirme hatası: " .. trunc(e, 70) .. " · sıradaki sonuç deneniyor…", 6)
                local nxt = next_candidate()
                if nxt then
                    S.tried = S.tried or {}
                    S.tried[tostring(nxt.provider) .. "|" .. tostring(nxt.id or nxt.release)] = true
                    render()
                    download_item(nxt, true)
                    return
                end
            end
            osd("İndirme hatası: " .. trunc(e, 90) .. ((it.page and it.page ~= "") and "  (o: sayfayı aç)" or ""), 7)
            render()
            return
        end
        local title = string.format("[trsub] %s · %s", label, trunc(it.release or "", 40))
        local _, added = load_sub(data.path, title, "tr")
        it.downloaded = true
        it.downloaded_path = data.path
        S.downloaded_files[#S.downloaded_files + 1] = data.path
        local extra = ""
        if (data.pack_cached or 0) > 1 then extra = string.format("  (+%d bölüm önbelleğe alındı)", data.pack_cached) end
        if data.created == false then extra = extra .. "  (zaten vardı)" end
        if added == false then extra = extra .. "  (yüklüydü, seçildi)" end
        log("yüklendi: " .. data.path .. extra)
        osd("✓ Türkçe altyazı yüklendi: [" .. label .. "] " .. trunc(it.release or "", 45) .. extra, 5)
        if o.close_menu_after_download then close_menu() else render() end
    end, false)
end
_G.trsub_download_item = download_item

_G.trsub_download_selected = function()
    local r = S.rows[S.sel]
    if r and r.kind == "item" then download_item(r.item, false)
    elseif r and r.kind == "action" then provider_action(r.provider, r.result) end
end
_G.trsub_open_selected = function()
    local r = S.rows[S.sel]
    if r and r.kind == "item" then
        open_url(r.item.page or r.item.url)
    elseif r and r.kind == "action" then
        if PROVIDER_SITES[r.provider] then open_url(PROVIDER_SITES[r.provider]) else provider_action(r.provider, r.result) end
    end
end
_G.trsub_download_best = function(silent)
    local best, count = best_item()
    if not best then
        if not silent then osd("İndirilecek sonuç yok", 3) end
        return
    end
    download_item(best, true)
end

-- ---------------------------------------------------------------------------
-- arama
-- ---------------------------------------------------------------------------
local function abort_all()
    for _, h in ipairs(S.handles) do pcall(mp.abort_async_command, h) end
    S.handles = {}
    if S.timeout_timer then S.timeout_timer:kill() S.timeout_timer = nil end
    S.pending = {}
    S.running = 0
end

local function on_search_done()
    local best, count = best_item()
    if S.verify_only then
        S.verify_only = false
        local answered, errors, skipped = 0, 0, 0
        for _, p in ipairs(enabled_providers()) do
            local result = S.results[p]
            if result then
                if result.status == "error" then errors = errors + 1
                elseif result.status == "skipped" then skipped = skipped + 1
                else answered = answered + 1 end
            end
        end
        S.notice = string.format("Kaynak testi bitti: %d yanıt, %d hata, %d atlandı · sonuç satırına tıkla: ayrıntı", answered, errors, skipped)
        osd(S.notice, 8)
        if S.menu_open then render() end
        return
    end
    if S.manual_search_only then
        S.manual_search_only = false
        S.notice = string.format("Elle başlık araması tamamlandı: %d sonuç · listeden tıkla: indir/yükle", count)
        osd(S.notice, 7)
        if S.menu_open then render() else open_menu() end
        return
    end
    S.notice = nil
    local nprov = #enabled_providers()
    if count == 0 then
        local errs = 0
        for _, p in ipairs(enabled_providers()) do
            local r = S.results[p]
            if r and r.status == "error" then errs = errs + 1 end
        end
        log(string.format("sonuç yok: %s (%d site, %d hata)", S.display, nprov, errs))
        if S.menu_open then render() else
            osd(string.format("Türkçe altyazı bulunamadı (%d site%s) · %s: menü", nprov, errs > 0 and (", " .. errs .. " hata") or "", o.key_menu), 5)
        end
        return
    end
    log(string.format("%d sonuç: %s · en iyi [%s] %s (%d)", count, S.display, best and (best.label or best.provider) or "-", best and best.release or "-", best and best.score or 0))
    if S.menu_open then render() return end
    if o.auto_download == "best" and best and (best.score or 0) >= (tonumber(o.auto_min_score) or 45) and not has_tr_sub() then
        download_item(best, true)
    elseif o.auto_download == "ask" then
        open_menu()
    else
        osd(string.format("%d Türkçe altyazı bulundu · en iyi: [%s] %s · %s: seç", count, best.label or best.provider, trunc(best.release or "", 40), o.key_menu), 6)
    end
end

local function start_search(force, title_override, verify_only, manual_search_only)
    if not S.media or S.media.path == "" then
        local current_media = collect_media()
        if current_media.path ~= "" then
            S.media = current_media
        elseif (title_override and title_override ~= "") or S.last_title_override then
            title_override = (title_override and title_override ~= "") and title_override or S.last_title_override
            S.media = {
                path = "", filename = tostring(title_override) .. ".mkv", dir = "",
                title = tostring(title_override), is_url = false,
            }
        else
            S.media = current_media
            osd("Açık video yok — menüden ‘Başlıkla ara’ ile film/dizi adını gir", 5)
            return
        end
    end
    detect_python(function(ok)
        if not ok then
            osd("Python bulunamadı — python.org'dan kur ('Add to PATH' işaretle) veya trsub.conf: python_path=", 8)
            return
        end
        abort_all()
        S.gen = S.gen + 1
        local gen = S.gen
        S.verify_only = verify_only == true
        S.manual_search_only = manual_search_only == true
        if title_override and title_override ~= "" then
            S.last_title_override = title_override
        elseif not verify_only then
            S.last_title_override = nil
        end
        S.results = {}
        S.query = nil
        S.display = ""
        S.sel_item = nil
        S.sel_provider = nil
        S.searched = true
        local provs = enabled_providers()
        local media = {}
        for k, v in pairs(S.media) do media[k] = v end
        if title_override and title_override ~= "" then media.title_override = title_override end
        S.running = #provs
        local has_file = (media.path or "") ~= ""
        for _, p in ipairs(provs) do
            S.pending[p] = true
            local h = run_backend({ cmd = "search", provider = p, media = media }, function(data, err)
                if gen ~= S.gen then return end
                S.pending[p] = nil
                S.running = math.max(0, S.running - 1)
                if data then
                    S.results[p] = data
                    if data.display and S.display == "" then S.display = data.display end
                    if data.query and not S.query then S.query = data.query end
                    dbg(string.format("[%s] %s %d sonuç %.1fs %s", p, data.status, data.total or 0, data.elapsed or 0, data.error or data.note or ""))
                else
                    S.results[p] = { status = "error", error = err, results = {}, label = LABELS[p] or p }
                    log("[" .. p .. "] " .. tostring(err))
                end
                if S.menu_open then render() end
                if S.running == 0 then
                    if S.timeout_timer then S.timeout_timer:kill() S.timeout_timer = nil end
                    on_search_done()
                end
            end, has_file)
            S.handles[#S.handles + 1] = h
        end
        S.timeout_timer = mp.add_timeout(tonumber(o.search_timeout) or 45, function()
            if gen ~= S.gen or S.running == 0 then return end
            for p, _ in pairs(S.pending) do
                S.results[p] = { status = "error", error = "zaman aşımı", results = {}, label = LABELS[p] or p }
            end
            for _, h in ipairs(S.handles) do pcall(mp.abort_async_command, h) end
            S.handles = {}
            S.pending = {}
            S.running = 0
            on_search_done()
        end)
        if not S.menu_open then
            osd(string.format("Türkçe altyazı aranıyor… (%d site)", #provs), 3)
        else
            render()
        end
    end)
end
_G.trsub_start_search = start_search

_G.trsub_manual_search = function()
    if UOSC_ACTIVE then
        uosc_open_manual_search()
        return
    end
    local ok, input = pcall(require, "mp.input")
    if not ok or not input or not input.get then
        osd("Elle arama için mpv 0.38+ gerekli. Alternatif: script-message trsub-search \"Başlık 2025\"", 6)
        return
    end
    local default = (S.query and S.query.title) or ""
    if S.query and S.query.year then default = default .. " " .. S.query.year end
    if S.query and S.query.episode then
        default = string.format("%s S%02dE%02d", default, tonumber(S.query.season) or 1, tonumber(S.query.episode) or 0)
    end
    input.get({
        prompt = "TR altyazı ara (başlık yıl / başlık S01E05): ",
        default_text = default,
        submit = function(text)
            input.terminate()
            if text and text ~= "" then
                S.display = ""
                start_search(true, text, false, true)
                open_menu()
            end
        end,
    })
end

local function toggle_menu()
    if S.menu_open then close_menu() return end
    if not S.searched then start_search(false) end
    open_menu()
end

-- ---------------------------------------------------------------------------
-- olaylar
-- ---------------------------------------------------------------------------
local function reset_for_new_file()
    abort_all()
    close_menu()
    S.gen = S.gen + 1
    S.results = {}
    S.query = nil
    S.display = ""
    S.marks = {}          -- video değişti: işaretler yeniden yüklenecek
    S.sys_report = nil    -- sistem kontrolü de dosyaya bağlı değil ama tazelensin
    S.last_title_override = nil
    S.verify_only = false
    S.manual_search_only = false
    S.searched = false
    S.downloading = false
    S.sel = 1
    S.sel_item = nil
    S.sel_provider = nil
    S.downloaded_files = {}
    if S.sync_handle then pcall(mp.abort_async_command, S.sync_handle) S.sync_handle = nil end
    S.syncing = false
    S.sync_gen = S.sync_gen + 1
    S.sync_state = nil
    S.media = collect_media()
end

mp.register_event("file-loaded", function()
    reset_for_new_file()
    -- sahne işaretlerini yükle (video değişince liste tazelenir)
    pcall(refresh_marks)
    pcall(refresh_history)
    if not o.auto_search then return end
    local m = S.media
    if m.path == "" then return end
    if m.duration and (tonumber(o.min_duration) or 0) > 0 and m.duration < (tonumber(o.min_duration) or 0) then
        dbg("kısa video, otomatik arama atlandı")
        return
    end
    if o.skip_if_tr_exists and has_tr_sub() then
        dbg("Türkçe altyazı zaten var, otomatik arama atlandı")
        return
    end
    -- harici altyazıların yüklenmesi için ufak gecikme
    local gen = S.gen
    mp.add_timeout(0.8, function()
        if gen ~= S.gen then return end
        if o.skip_if_tr_exists and has_tr_sub() then return end
        _G.trsub_probe_embedded(function(found)
            if gen ~= S.gen then return end
            if found and not has_tr_sub() then
                S.notice = "Videoda gömülü Türkçe altyazı var · menüden ‘Gömülü Türkçe altyazıyı çıkar’"
                osd(S.notice, 6)
            end
            start_search(false)
        end)
    end)
end)

-- Gömülü Türkçe altyazı izi varsa (ffprobe) bildir; arama hiç sonuç vermezse
-- doğrudan çıkarmayı öner. Ağ gerekmez, en hızlı kazanç.
local function probe_embedded_subs(cb)
    if not o.probe_embedded_subs then if cb then cb(false) end return end
    local m = S.media
    if not m or not m.path or m.path == "" or m.is_url then if cb then cb(false) end return end
    run_backend({ cmd = "probe_subs", path = m.path }, function(data)
        local trs = {}
        if data and data.ok then
            for _, t in ipairs(data.tracks or {}) do
                if t.tr then trs[#trs + 1] = t end
            end
            S.has_embedded_tr = #trs > 0
            if #trs > 0 then
                dbg(string.format("gömülü TR altyazı izi: %d", #trs))
            end
        end
        if cb then cb(#trs > 0) end
    end, false)
end
_G.trsub_probe_embedded = probe_embedded_subs

mp.register_event("end-file", function()
    abort_all()
    if S.sync_handle then pcall(mp.abort_async_command, S.sync_handle) S.sync_handle = nil end
    S.syncing = false
    S.sync_gen = S.sync_gen + 1
    S.sync_state = nil
    close_menu()
end)

-- ---------------------------------------------------------------------------
-- otomatik altyazı eşitleme (LAPSE / alass / ffsubsync) + geri alma
-- ---------------------------------------------------------------------------
local function find_active_tracks()
    local tracks = mp.get_property_native("track-list") or {}
    local active_sub = nil
    local audio_ordinal = nil
    local a_idx = 0
    for _, t in ipairs(tracks) do
        if t.type == "audio" then
            if t.selected then audio_ordinal = a_idx end
            a_idx = a_idx + 1
        elseif t.type == "sub" and t.selected then
            active_sub = t
        end
    end
    return active_sub, audio_ordinal
end

function sync_active_subtitle()
    if S.syncing then
        if S.sync_handle then pcall(mp.abort_async_command, S.sync_handle) S.sync_handle = nil end
        S.syncing = false
        S.sync_gen = S.sync_gen + 1
        osd("Altyazı eşitleme iptal edildi", 3)
        return
    end
    local vpath = mp.get_property("path") or ""
    if vpath == "" or vpath:match("^%a[%w+.-]*://") then
        osd("Eşitleme için yerel bir video dosyası açık olmalı", 4)
        return
    end
    local sub, audio_idx = find_active_tracks()
    if not sub then
        osd("Eşitlenecek seçili bir altyazı yok — önce bir altyazı seç", 4)
        return
    end
    if S.sync_state and S.sync_state.synced_sid and sub.id == S.sync_state.synced_sid then
        osd("Zaten eşitlenmiş parça seçili — önce Geri Al (Alt+Z) ile orijinale dön", 5)
        return
    end

    local orig_sid = sub.id
    local orig_delay = mp.get_property_number("sub-delay") or 0
    local sub_ext = sub.external == true
    local sub_file = sub["external-filename"] or ""
    local sub_ff = sub["ff-index"]
    local sub_codec = sub.codec or ""

    detect_python(function(ok)
        if not ok then
            osd("Python bulunamadı — eşitleme çalıştırılamadı", 6)
            return
        end
        S.syncing = true
        S.sync_stage = "hazırlanıyor"
        S.sync_started = mp.get_time()
        S.sync_last = nil
        -- seçili ses izinin okunur adı (panelde gösterilir)
        local alabel = "-"
        do
            local ord = 0
            for _, t in ipairs(mp.get_property_native("track-list") or {}) do
                if t.type == "audio" then
                    ord = ord + 1
                    if audio_idx and audio_idx == t.id then
                        alabel = string.format("%s (iz %d)", tostring(t.lang or "?"), ord)
                    end
                end
            end
        end
        S.sync_audio_label = alabel
        refresh_open_menu()
        -- menü açıksa geçen süreyi canlı tut (1 sn'de bir tazele)
        if S.menu_open and UOSC_ACTIVE and not S.sync_timer then
            local tgen = S.sync_gen
            S.sync_timer = mp.add_periodic_timer(1.0, function()
                if not S.syncing or tgen ~= S.sync_gen then
                    if S.sync_timer then S.sync_timer:kill() S.sync_timer = nil end
                    refresh_open_menu()
                    return
                end
                refresh_open_menu()
            end)
        end
        S.sync_gen = S.sync_gen + 1
        local sgen = S.sync_gen
        local fgen = S.gen
        local fsize = mp.get_property_number("file-size") or 0
        if fsize >= 10 * 1024 * 1024 * 1024 then
            osd(string.format("Büyük dosya (%.1f GB) eşitleniyor — disk hızına göre birkaç dakika sürebilir… tekrar bas: iptal", fsize / (1024 * 1024 * 1024)), 8)
        else
            osd("Altyazı eşitleniyor (LAPSE/alass)… tekrar bas: iptal", 6)
        end
        local cfg = backend_config()
        cfg.sync_timeout = tonumber(o.sync_timeout) or 360
        S.sync_handle = run_backend({
            cmd = "sync",
            video_path = vpath,
            sub_path = sub_file,
            sub_external = sub_ext,
            sub_ff_index = sub_ff,
            sub_codec = sub_codec,
            audio_track = audio_idx,
            cache_dir = CACHE_DIR,
            config = cfg,
        }, function(data, err)
            if sgen ~= S.sync_gen or fgen ~= S.gen then return end
            S.syncing = false
            S.sync_handle = nil
            if not data then
                osd("Eşitleme hatası: " .. trunc(tostring(err), 90), 7)
                S.sync_stage = "hata"
                S.sync_last = { ok = false, elapsed = mp.get_time() - (S.sync_started or mp.get_time()),
                                summary = tostring(data and data.error or err or "bilinmeyen hata"),
                                engines_tried = (data and data.engines_tried) or {} }
                refresh_open_menu()
                return
            end
            if not data.ok then
                osd("Eşitleme başarısız: " .. trunc(tostring(data.error or "bilinmeyen hata"), 100), 8)
                S.sync_stage = "hata"
                S.sync_last = { ok = false, elapsed = mp.get_time() - (S.sync_started or mp.get_time()),
                                summary = tostring(data and data.error or err or "bilinmeyen hata"),
                                engines_tried = (data and data.engines_tried) or {} }
                refresh_open_menu()
                return
            end
            if data.status == "already_synced" then
                S.sync_stage = "bitti"
                S.sync_last = {
                    ok = true, engine = tostring(data.engine or ""), verdict = tostring(data.verdict or ""),
                    offset_ms = tonumber(data.offset_ms), cues_in = tonumber(data.cues_in),
                    cues_out = tonumber(data.cues_out), elapsed = tonumber(data.elapsed),
                    summary = tostring(data.summary or ""), already = true,
                    engines_tried = data.engines_tried or {},
                }
                refresh_open_menu()
                osd("✓ " .. tostring(data.summary or "Altyazı zaten senkron"), 5)
                return
            end
            local outp = data.output_path
            if not outp or outp == "" then
                osd("Eşitleme çıktı dosyası üretemedi", 6)
                return
            end
            mp.set_property_number("sub-delay", 0)
            local eng = tostring(data.engine or "sync")
            mp.commandv("sub-add", outp, "select", "[trsub-sync] " .. eng, "tr")
            local new_sid = nil
            for _, t in ipairs(mp.get_property_native("track-list") or {}) do
                if t.type == "sub" and t.selected then
                    new_sid = t.id
                    break
                end
            end
            S.sync_state = {
                orig_sid = orig_sid,
                orig_sub_delay = orig_delay,
                synced_path = outp,
                synced_sid = new_sid,
                engine = eng,
            }
            S.sync_stage = "bitti"
            S.sync_last = {
                ok = true, engine = tostring(data.engine or ""), verdict = tostring(data.verdict or ""),
                offset_ms = tonumber(data.offset_ms), cues_in = tonumber(data.cues_in),
                cues_out = tonumber(data.cues_out), elapsed = tonumber(data.elapsed),
                summary = tostring(data.summary or ""), path = outp,
                engines_tried = data.engines_tried or {},
            }
            refresh_open_menu()
            osd("✓ " .. tostring(data.summary or "Altyazı eşitlendi") .. " · Geri al: Alt+Z", 7)
        end, true)
    end)
end

function undo_sync_subtitle()
    local st = S.sync_state
    if not st then
        osd("Geri alınacak altyazı eşitlemesi yok", 3)
        return
    end
    local remove_sid = st.synced_sid
    if not remove_sid and st.synced_path then
        local target = st.synced_path:lower():gsub("\\", "/")
        for _, t in ipairs(mp.get_property_native("track-list") or {}) do
            if t.type == "sub" and t["external-filename"] then
                if tostring(t["external-filename"]):lower():gsub("\\", "/") == target then
                    remove_sid = t.id
                    break
                end
            end
        end
    end
    if remove_sid then pcall(mp.commandv, "sub-remove", tostring(remove_sid)) end
    if st.orig_sid then pcall(mp.set_property_native, "sid", st.orig_sid) end
    pcall(mp.set_property_number, "sub-delay", tonumber(st.orig_sub_delay) or 0)
    if st.synced_path and st.synced_path ~= "" then
        pcall(os.remove, st.synced_path)
    end
    S.sync_state = nil
    osd("↶ Orijinal altyazı geri yüklendi", 4)
end

mp.add_key_binding(o.key_sync, "sync", sync_active_subtitle)
mp.add_key_binding(o.key_sync_undo, "sync-undo", undo_sync_subtitle)
-- sahne işareti: şu anki konumu kaydet (varsayılan Alt+B)
mp.add_key_binding(o.key_mark, "mark-add", mark_add)
mp.register_script_message("trsub-mark-add", mark_add)
mp.register_script_message("trsub-marks-refresh", function() refresh_marks() end)

mp.register_script_message("trsub-sync", sync_active_subtitle)
mp.register_script_message("trsub-sync-undo", undo_sync_subtitle)

mp.add_key_binding(o.key_menu, "menu", toggle_menu)
mp.add_key_binding(o.key_research, "research", function()
    S.display = ""
    start_search(true, S.last_title_override)
    if not S.menu_open then open_menu() end
end)
mp.add_key_binding(o.key_best, "best", function()
    if not S.searched then
        start_search(false)
        osd("Arama başladı; bitince en iyi sonuç indirilecek", 3)
        local gen = S.gen
        local t
        t = mp.add_periodic_timer(0.5, function()
            if gen ~= S.gen then t:kill() return end
            if S.running == 0 and S.searched then
                t:kill()
                _G.trsub_download_best(false)
            end
        end)
        return
    end
    _G.trsub_download_best(false)
end)

-- script-message trsub-search "Başlık 2025"  → elle arama (input.conf / konsoldan)
mp.register_script_message("trsub-search", function(text)
    S.display = ""
    start_search(true, text, false, true)
    open_menu()
end)
mp.register_script_message("trsub-menu", function()
    pcall(refresh_history)   -- geçmiş/favori satırı bayat kalmasın
    toggle_menu()
end)

detect_python(function(ok)
    if ok then
        -- backend sürümünü logla (sessiz)
        run_backend({ cmd = "providers" }, function(data)
            if data and data.ok then dbg("backend v" .. tostring(data.version)) end
        end, false)
    end
end)
log("trsub yüklendi · backend: " .. BACKEND .. " · log: " .. LOG_PATH)
