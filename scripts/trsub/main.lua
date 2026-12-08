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
    providers = "cache,altyazidb,thesubtitledb,opensubtitles,turkcealtyazi,yifysubtitles,gestdown,anizium,subdl,subsource,subtitlecat,subf2m,tvsubtitles,animekalesi,animekalesi_archive",
    machine_translations = true,   -- makine çevirilerini de listele (SubtitleCat, SubDL AI)
    max_results_per_provider = 15,
    -- API anahtarları / oturumlar
    subdl_api_key = "",            -- https://subdl.com/panel/api
    subsource_api_key = "",        -- kişisel anahtar: https://subsource.net/api-docs
    altyazidb_api_key = "",         -- resmî API: giriş → Profil → Geliştirici API sekmesi
    opensubtitles_api_key = "",    -- https://www.opensubtitles.com/consumers
    opensubtitles_username = "",
    opensubtitles_password = "",
    anizium_session = "",          -- anizium.de user-session (yalnızca anime altyazı)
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
    tried = {},         -- denenmiş sonuç anahtarları (provider|id); yeni aramada sıfırlanır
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
}
local PY = nil
local LABELS = {
    cache = "Yerel paket önbelleği", altyazidb = "AltyaziDB", altyazidb_api = "AltyaziDB (resmî API)",
    thesubtitledb = "The Subtitle DB",
    turkcealtyazi = "TürkçeAltyazı",
    yifysubtitles = "YIFY Subtitles", gestdown = "Gestdown (Addic7ed)", anizium = "Anizium",
    subdl = "SubDL", subsource = "SubSource (deneysel)", opensubtitles = "OpenSubtitles", subtitlecat = "SubtitleCat",
    subf2m = "SubF2M", tvsubtitles = "TVsubtitles.net", animekalesi = "AnimeKalesi", animekalesi_archive = "AnimeKalesi Arşiv",
}

local ACTIVE_PROVIDERS = {
    cache = true, altyazidb = true, altyazidb_api = true, thesubtitledb = true, opensubtitles = true, turkcealtyazi = true,
    yifysubtitles = true, gestdown = true, anizium = true,
    subdl = true, subsource = true, subtitlecat = true,
    subf2m = true, tvsubtitles = true, animekalesi = true, animekalesi_archive = true,
}
local DEFAULT_PROVIDERS = { "cache", "altyazidb", "altyazidb_api", "thesubtitledb", "opensubtitles", "turkcealtyazi", "yifysubtitles", "gestdown", "anizium", "subdl", "subsource", "subtitlecat", "subf2m", "tvsubtitles", "animekalesi", "animekalesi_archive" }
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

local function save_setting(name, value, label)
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
        if _G.trsub_start_search then _G.trsub_start_search(true, S.last_title_override, true) end
    end, false)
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
            S.menu_open = true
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

-- AltyaziDB anahtar sayfası: /profil 404 veriyordu (site DLE'ye geçti).
-- Anahtar, giriş yapılmış oturumda Profil -> "Geliştirici API" sekmesinden alınır.
local ALTYAZIDB_KEY_PAGE = "https://altyazidb.com/index.php?do=login"
local ALTYAZIDB_KEY_HELP = "Giriş yap -> Profil -> Geliştirici API sekmesi -> yeni anahtar"

local PROVIDER_SITES = {
    altyazidb = "https://altyazidb.online",
    altyazidb_api = "https://altyazidb.com",
    thesubtitledb = "https://thesubtitledb.org",
    opensubtitles = "https://www.opensubtitles.com",
    turkcealtyazi = "https://turkcealtyazi.org",
    yifysubtitles = "https://yifysubtitles.ch",
    gestdown = "https://www.addic7ed.com",
    anizium = "https://anizium.de",
    subdl = "https://subdl.com/panel/api",
    subsource = "https://subsource.net/api-docs",
    subtitlecat = "https://www.subtitlecat.com",
    subf2m = "https://subf2m.co",
    tvsubtitles = "https://www.tvsubtitles.net",
    animekalesi = "https://animekalesi.com",
    animekalesi_archive = "https://github.com/ewgsta/animekalesi",
}

local function provider_action(provider, result)
    local label = LABELS[provider] or provider
    local reason = tostring((result and (result.error or result.note)) or "sonuç bulunamadı")
    local low = reason:lower()
    if provider == "subdl" and (not tostring(o.subdl_api_key or ""):match("%S") or low:find("api anahtarı", 1, true)) then
        prompt_setting("subdl_api_key", "SubDL ücretsiz API anahtarı (subdl.com/panel/api)", "SubDL API anahtarı")
    elseif provider == "altyazidb_api" and (not tostring(o.altyazidb_api_key or ""):match("%S") or low:find("anahtar", 1, true)) then
        prompt_setting("altyazidb_api_key", "AltyaziDB resmî API anahtarı · " .. ALTYAZIDB_KEY_HELP, "AltyaziDB API anahtarı")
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
_G.trsub_config_altyazidb_api = function() prompt_setting("altyazidb_api_key", "AltyaziDB resmî API anahtarı · " .. ALTYAZIDB_KEY_HELP, "AltyaziDB API anahtarı") end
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
    local is_local = not url:match("^%a[%w+.-]*://")
    local handle = mp.command_native_async({ name = "subprocess", args = args, playback_only = false, detach = true },
        function(ok, res)
            -- Gerçek mpv imzası callback(success, result, error). Başarı = true ve
            -- result.status == 0. Tarayıcının kendi çıkış kodu (ör. xdg-open 3)
            -- başarısızlık DEĞİLDİR; başarıyı yalnızca ok bayrağı belirler.
            local failed = (ok == false)
            if failed then
                -- Yankılanan hata mesajı: kullanıcı linki elle açabilsin (sessiz kalmasın)
                osd((is_local and "Dosya açılamadı · yol: " or "Tarayıcı açılamadı · link: ") .. trunc(url, 70), 8)
            end
        end)
    if handle == nil then
        -- command_native_async reddetti: geri çağrı hiç gelmeyecek, burada söyle
        osd((is_local and "Dosya açılamadı · yol: " or "Tarayıcı açılamadı · link: ") .. trunc(url, 70), 8)
        return
    end
    osd("Tarayıcıda açılıyor…", 2)
end

local function open_folder(path)
    if not path or path == "" then return end
    local dir = path
    -- dosya verildiyse klasörünü al
    local info = utils.file_info and utils.file_info(dir)
    if (not info or info.is_file or info.type == "file") and dir:match("%.[%w]+$") then
        local d = utils.split_path(dir)
        if d and d ~= "" then dir = d end
    end
    dir = dir:gsub("[/\\]+$", "")
    if dir == "" then return end
    if utils.file_info then
        local dinfo = utils.file_info(dir)
        if not dinfo or (dinfo.is_file or dinfo.type == "file") then
            osd("Klasör bulunamadı: " .. trunc(dir, 60), 5)
            return
        end
    end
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

local all_items, render, close_menu, open_menu
local resync_active, restore_backup, resync_subtitle, load_sub
local sync_active_subtitle, undo_sync_subtitle
-- Bu fonksiyonlar tanımlarından ÖNCE çağrılıyor (menü geri çağrıları, tuş
-- bağlamaları). Lua 5.1'de "local function" tanımı satırına kadar görünmez;
-- bu yüzden ileri bildirim (forward declaration) ŞART. Eksik olduğunda
-- "attempt to call global 'download_item' (a nil value)" hatası çıkıyor ve
-- uosc menüsündeki satırlar sessizce ölü kalıyordu.
local download_item, select_local_sub, extract_embedded_sub, delete_subtitle_file
local next_candidate, tool_close, tool_state, tool_ov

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

select_local_sub = function(path)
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

delete_subtitle_file = function(path, it)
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

extract_embedded_sub = function()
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

local function uosc_item_hint(it)
    local plain = {}
    local ass = {}
    local sc = tonumber(it.score) or 0
    local sc_col = (sc >= 45) and "66EE77" or ((sc >= 15) and "55CCFF" or "9999BB")
    local sc_txt = string.format("%dp", sc)
    plain[#plain + 1] = sc_txt
    ass[#ass + 1] = string.format("{\\1a&H00&\\b1\\1c&H%s&}%s{\\b0}", sc_col, sc_txt)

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
                title = "Altyazıyı kaydır (senkron düzelt)", icon = "sync", value = "resync_menu", keep_open = true,
                actions = {
                    { name = "delay_later", icon = "add", label = "Geçici gecikme +0,1 sn" },
                    { name = "delay_earlier", icon = "remove", label = "Geçici gecikme -0,1 sn" },
                    { name = "delay_reset", icon = "restart_alt", label = "Geçici gecikmeyi sıfırla" },
                    { name = "resync_plus", icon = "fast_forward", label = "Dosyayı 0,5 sn ileri kaydır" },
                    { name = "resync_minus", icon = "fast_rewind", label = "Dosyayı 0,5 sn geri kaydır" },
                    { name = "resync_plus_big", icon = "keyboard_double_arrow_right", label = "Dosyayı 5 sn ileri kaydır" },
                    { name = "resync_minus_big", icon = "keyboard_double_arrow_left", label = "Dosyayı 5 sn geri kaydır" },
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
                actions = { { name = "open_site", icon = "open_in_new", label = "AltyaziDB giriş sayfasını aç (Profil → Geliştirici API)" } },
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
            local lhint = loc.active and "✓ AKTİF" or "hazır"
            items[#items + 1] = {
                title = trunc(loc.name, 62),
                ass_safe_title = string.format(
                    "{\\fscx92\\fscy86}%s\\N{\\fscx76\\fscy72\\alpha&H48&}↳ %s",
                    uosc_escape(trunc(loc.name, 62)), uosc_escape(trunc(loc.path, 68))
                ),
                hint = lhint,
                icon = loc.active and "check_circle" or "description",
                active = loc.active,
                value = lkey,
                keep_open = true,
                actions = {
                    { name = "open_folder", icon = "folder_open", label = "Altyazının klasörünü aç" },
                    { name = "delete_sub", icon = "delete", label = "Altyazıyı diskten sil" },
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
                    local ass_title = string.format(
                        "{\\fscx92\\fscy86}%s\\N{\\fscx76\\fscy72\\alpha&H48&}↳ %s",
                        uosc_escape(main_txt), uosc_escape(sub_txt)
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
                        row_actions[#row_actions + 1] = { name = "open_folder", icon = "folder_open", label = "Altyazının klasörünü aç" }
                        row_actions[#row_actions + 1] = { name = "delete_sub", icon = "delete", label = "Altyazıyı diskten sil" }
                    end
                    if not it.downloaded and ((it.page and it.page ~= "") or (it.url and it.url ~= "")) then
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
            title = "Sonuç bulunamadı — 'Film / dizi ara…' ile farklı ad dene",
            ass_safe_title = "{\\1c&H7088FF&}Sonuç bulunamadı — 'Film / dizi ara…' ile farklı ad dene",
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
    S.menu_open = true
    local json = utils.format_json(menu)
    if json then
        -- Arama paleti de bir uosc menüsüdür; durumu tutarlı tut, aksi halde
        -- submit sonrası open_menu "update-menu"ya düşüp sessizce kaybolur.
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
    add("MBTN_LEFT", "mouse", function()
        local pos = mp.get_property_native("mouse-pos")
        local mx = type(pos) == "table" and (pos.x or pos[1]) or nil
        local y = type(pos) == "table" and (pos.y or pos[2]) or nil
        if not y then return end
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
    if tool_close then pcall(tool_close) end
    if UOSC_ACTIVE then
        mp.commandv("script-message-to", "uosc", "close-menu", "trsub-menu")
        return
    end
    unbind_menu_keys()
    ov:remove()
end
_G.trsub_close_menu = close_menu

open_menu = function()
    if tool_close then pcall(tool_close) end
    if UOSC_ACTIVE then
        -- HER ZAMAN "open-menu" gönder. "update-menu" yalnızca AYNI tipte bir
        -- menü açıkken çalışır (uosc: Menu:is_open(data.type)); arama
        -- paletinden sonuç listesine dönerken tip farklı olduğu için
        -- update sessizce yok sayılıyor ve buton ölü görünüyordu.
        S.menu_open = true
        uosc_push_menu(true)
        return
    end
    if S.menu_open then render() return end
    S.menu_open = true
    bind_menu_keys()
    render()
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
            if ev.action == "open_site" then open_url(ALTYAZIDB_KEY_PAGE) else _G.trsub_config_altyazidb_api() end
        elseif val == "cfg_subsource" then
            if ev.action == "open_site" then open_url("https://subsource.net/api-docs") else _G.trsub_config_subsource() end
        elseif val == "cfg_anizium" then
            if ev.action == "open_site" then open_url(PROVIDER_SITES.anizium) else _G.trsub_config_anizium() end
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
        elseif val == "open_log" then
            local linfo = utils.file_info and utils.file_info(LOG_PATH)
            if linfo then
                -- open_url açamazsa yolu söyler (çift mesaj yazmıyoruz)
                open_url(LOG_PATH)
            elseif linfo == nil and utils.file_info then
                osd("Log dosyası henüz yok: " .. trunc(LOG_PATH, 60), 5)
            else
                osd("Log yolu: " .. trunc(LOG_PATH, 70), 6)
            end
        elseif val == "resync_menu" then
            local act = ev.action
            if act == "delay_later" or act == "delay_earlier" or act == "delay_reset" then
                local delay = mp.get_property_number("sub-delay") or 0
                if act == "delay_reset" then delay = 0
                elseif act == "delay_later" then delay = delay + 0.1
                else delay = delay - 0.1 end
                mp.set_property_number("sub-delay", delay)
                osd(string.format("Geçici altyazı gecikmesi: %+.1f sn", delay), 3)
            elseif act == "resync_plus" then resync_active("plus")
            elseif act == "resync_minus" then resync_active("minus")
            elseif act == "resync_plus_big" then resync_active("big")
            elseif act == "resync_minus_big" then resync_active("big_minus")
            else
                -- Satıra düz tıklama: olu buton olmasın, ne yapılacağını söyle.
                osd("Kaydırma: sağdaki okları kullan (◀ ▶ 0,5 sn · ◀◀ ▶▶ 5 sn) · Alt+S: otomatik eşitle", 6)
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
            if ev.action == "delete_sub" then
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
            if ev.action == "delete_sub" and it.downloaded_path then
                delete_subtitle_file(it.downloaded_path, it)
            elseif ev.action == "restore_backup" and it.downloaded_path then
                restore_backup(it.downloaded_path)
            elseif ev.action == "open_folder" and it.downloaded_path then
                open_folder(it.downloaded_path)
            elseif ev.action == "resync_plus" and it.downloaded_path then
                resync_subtitle(it.downloaded_path, tonumber(o.resync_step) or 0.5)
            elseif ev.action == "resync_minus" and it.downloaded_path then
                resync_subtitle(it.downloaded_path, -(tonumber(o.resync_step) or 0.5))
            elseif ev.action == "resync_plus_big" and it.downloaded_path then
                resync_subtitle(it.downloaded_path, (tonumber(o.resync_step) or 0.5) * 10)
            elseif ev.action == "resync_minus_big" and it.downloaded_path then
                resync_subtitle(it.downloaded_path, -(tonumber(o.resync_step) or 0.5) * 10)
            elseif ev.action == "open_page" then
                local target = it.page or it.url
                if target and target ~= "" then open_url(target)
                else osd("Bu sonucun açılacak bir sayfası yok", 4) end
            else
                download_item(it, false)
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
next_candidate = function(avoid)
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
        local total = 0
        for _, x in ipairs(all_items()) do
            if not x.browser_only and not x.downloaded then total = total + 1 end
        end
        if total == 0 then
            osd("Denenecek sonuç yok — önce bir arama yap (r) veya 'Film / dizi ara…'", 6)
        else
            osd(string.format("Tüm sonuçlar denendi (%d) — 'Film / dizi ara…' ile başka başlık dene", total), 6)
        end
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

download_item = function(it, auto)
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
        S.tried = {}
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

sync_active_subtitle = function()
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

    -- Mark the job before asynchronous Python detection to prevent double starts
    -- and to invalidate pending detection on cancel or file change.
    S.syncing = true
    S.sync_gen = S.sync_gen + 1
    local sgen = S.sync_gen
    local fgen = S.gen
    local started = mp.get_time()
    local function selection_unchanged()
        local current_sub, current_audio = find_active_tracks()
        return mp.get_property("path") == vpath and current_sub and
            current_sub.id == orig_sid and current_audio == audio_idx and
            (mp.get_property_number("sub-delay") or 0) == orig_delay
    end
    detect_python(function(ok)
        if sgen ~= S.sync_gen or fgen ~= S.gen then return end
        if not ok then
            S.syncing = false
            osd("Python bulunamadı — eşitleme çalıştırılamadı", 6)
            return
        end
        if not selection_unchanged() then
            S.syncing = false
            osd("Ses veya altyazı değişti; eşitleme başlatılmadı", 5)
            return
        end
        local fsize = mp.get_property_number("file-size") or 0
        if fsize >= 10 * 1024 * 1024 * 1024 then
            osd(string.format("Büyük dosya (%.1f GB) eşitleniyor — disk hızına göre birkaç dakika sürebilir… tekrar bas: iptal", fsize / (1024 * 1024 * 1024)), 8)
        else
            osd("Altyazı eşitleniyor (LAPSE/alass)… tekrar bas: iptal", 6)
        end
        local progress_timer
        progress_timer = mp.add_periodic_timer(15, function()
            if sgen ~= S.sync_gen or fgen ~= S.gen or not S.syncing then
                progress_timer:kill()
                return
            end
            local elapsed = math.floor(mp.get_time() - started)
            osd(string.format("Eşitleme sürüyor · %02d:%02d · Alt+S: iptal", math.floor(elapsed / 60), elapsed % 60), 4)
        end)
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
            if not selection_unchanged() then
                osd("Ses, altyazı veya gecikme değişti; sonuç uygulanmadı", 6)
                return
            end
            if not data then
                osd("Eşitleme hatası: " .. trunc(tostring(err), 90), 7)
                return
            end
            if not data.ok then
                osd("Eşitleme başarısız: " .. trunc(tostring(data.error or "bilinmeyen hata"), 100), 8)
                return
            end
            if data.status == "already_synced" then
                -- Geri Al (Alt+Z) için de durum kaydet: aksi halde "geri alınacak
                -- eşitleme yok" der ve buton ölü kalır.
                S.sync_state = {
                    orig_sid = orig_sid,
                    orig_sub_delay = orig_delay,
                    synced_path = data.output_path,
                    synced_sid = orig_sid,
                    engine = tostring(data.engine or "sync"),
                    already = true,
                }
                osd("✓ " .. tostring(data.summary or "Altyazı zaten senkron"), 5)
                return
            end
            local outp = data.output_path
            if not outp or outp == "" then
                osd("Eşitleme çıktı dosyası üretemedi", 6)
                return
            end
            local eng = tostring(data.engine or "sync")
            local added = mp.commandv("sub-add", outp, "select", "[trsub-sync] " .. eng, "tr")
            if not added then
                osd("Eşitlenmiş altyazı yüklenemedi; orijinal korundu", 6)
                return
            end
            mp.set_property_number("sub-delay", 0)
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
            osd("✓ " .. tostring(data.summary or "Altyazı eşitlendi") .. string.format(" · %.0f sn · Geri al: Alt+Z", mp.get_time() - started), 7)
        end, true)
    end)
end

undo_sync_subtitle = function()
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
mp.register_script_message("trsub-sync", sync_active_subtitle)
mp.register_script_message("trsub-sync-undo", undo_sync_subtitle)
mp.register_script_message("trsub-control", function(action)
    if action == "minus" or action == "plus" or action == "big_minus" or action == "big" then
        resync_active(action)
    elseif action == "restore" then
        local p = active_sub_path()
        if p then restore_backup(p) else osd("Geri alınacak harici altyazı yok", 4) end
    elseif action == "folder" then
        local p = active_sub_path() or (S.media and S.media.dir)
        if p and p ~= "" then open_folder(p) else osd("Altyazı klasörü bulunamadı", 4) end
    elseif action == "delete" then
        -- Never delete a stale downloaded file when an embedded track is selected.
        local selected
        for _, track in ipairs(mp.get_property_native("track-list") or {}) do
            if track.type == "sub" and track.selected and track.external and track["external-filename"] then
                selected = track["external-filename"]
                break
            end
        end
        if selected then delete_subtitle_file(selected, nil)
        else osd("Silinecek seçili harici altyazı yok", 4) end
    end
end)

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

-- ---------------------------------------------------------------------------
-- alt çubuk araç şeridi (↻ butonuna SAĞ TIK)
-- ---------------------------------------------------------------------------
-- uosc'nin standart Button'u yalnızca sol tıkı bilir. Sağ tık, scripts/uosc/
-- içindeki TrsubHoldButton tarafından "trsub-tools-open" mesajına bağlanır ve
-- imlecin hemen üstünde 9 araçlık bir şerit açılır. Şerit, tıklanan butona göre
-- yatay ortalanır, açılış anındaki y'ye sabitlenir (fareyi takip etmez; aksi
-- halde imleç butona binemez), 1-9 tuşları ve Esc ile yönetilir.
local TOOLS = {
    { icon = "sync",          title = "Otomatik eşitle (Alt+S)", action = function() sync_active_subtitle() end },
    { icon = "undo",          title = "Eşitlemeyi geri al (Alt+Z)", action = function() undo_sync_subtitle() end },
    { icon = "fast_rewind",   title = "0,5 sn geri", action = function() resync_active("minus") end },
    { icon = "fast_forward",  title = "0,5 sn ileri", action = function() resync_active("plus") end },
    { icon = "skip_previous", title = "5 sn geri", action = function() resync_active("big_minus") end },
    { icon = "skip_next",     title = "5 sn ileri", action = function() resync_active("big") end },
    { icon = "restore",       title = "Yedekten geri yükle", action = function()
        local p = active_sub_path()
        if p then restore_backup(p) else osd("Geri alınacak harici altyazı yok", 4) end
    end },
    { icon = "folder_open",   title = "Altyazı klasörünü aç", action = function()
        open_folder(active_sub_path() or (S.media and S.media.dir) or CACHE_DIR)
    end },
    { icon = "delete",        title = "Seçili altyazıyı sil", action = function()
        local found
        for _, track in ipairs(mp.get_property_native("track-list") or {}) do
            if track.type == "sub" and track.selected and track.external and track["external-filename"] then
                found = track["external-filename"]
                break
            end
        end
        if found then delete_subtitle_file(found, nil) else osd("Silinecek seçili harici altyazı yok", 4) end
    end },
}

local TOOL_BTN, TOOL_GAP, TOOL_PAD, TOOL_BAND = 34, 6, 10, 42

local function osd_size()
    local w = mp.get_property_number("osd-width") or (mp.get_property_number("width") or 0)
    local h = mp.get_property_number("osd-height") or (mp.get_property_number("height") or 0)
    if (not w or w <= 0) or (not h or h <= 0) then
        local ok, res = pcall(mp.get_osd_size)
        if ok and type(res) == "table" and (res[1] or 0) > 0 then
            w, h = res[1], res[2]
        elseif ok and type(res) == "number" and res > 0 then
            w, h = res, tonumber(select(2, pcall(mp.get_osd_size))) or 720
        end
    end
    return math.max(320, tonumber(w) or 1280), math.max(200, tonumber(h) or 720)
end

local function tool_geometry()
    local w, h = osd_size()
    local total = #TOOLS * TOOL_BTN + (#TOOLS - 1) * TOOL_GAP + TOOL_PAD * 2
    local mouse = mp.get_property_native("mouse-pos")
    local mx = type(mouse) == "table" and (mouse.x or mouse[1]) or nil
    local my = type(mouse) == "table" and (mouse.y or mouse[2]) or nil
    if not mx then mx, my = math.floor(w / 2), math.floor(h * 0.85) end
    local x = math.floor(mx - total / 2)
    x = math.max(TOOL_PAD, math.min(x, w - total - TOOL_PAD))
    local y = math.floor((my or h) - TOOL_BAND - 12)
    y = math.max(TOOL_PAD, math.min(y, h - TOOL_BAND - TOOL_PAD))
    return { x = x, y = y, w = total, h = TOOL_BAND, buttons = {} }
end

-- Test/geliştirme için geometri anlık görüntüsü (gerçek uygulamada kullanılmaz)
_G.trsub_tools__geometry_snapshot = function()
    local g = tool_state and tool_state.geo or tool_geometry()
    return { x = g.x, y = g.y, total_w = g.w, total_h = g.h }
end
_G.trsub_tools__button_x = function(i)
    local g = tool_state and tool_state.geo or tool_geometry()
    local b = g.buttons[i or 1]
    return b and b.x or g.x
end

tool_close = function()
    if not tool_state then return end
    tool_state = nil
    for i = 1, #TOOLS do pcall(mp.remove_key_binding, "trsub-tool-" .. i) end
    pcall(mp.remove_key_binding, "trsub-tool-esc")
    pcall(mp.remove_key_binding, "trsub-t-click")
    if tool_ov then pcall(function() tool_ov:remove() end) end
end
_G.trsub_tools_close = tool_close

local function tool_draw()
    local st = tool_state
    if not st then return end
    local g = st.geo
    local hover = st.hover
    local px, py, pw, ph = g.x, g.y, g.w, g.h
    local fs = math.floor(TOOL_BTN * 0.52)
    local parts = {
        string.format("{\\an7\\pos(%d,%d)\\bord1.5\\shad0\\3c&H000000&\\1c&HFFFFFF&\\alpha&H10&\\p1}m 6 0 l %d 0 %d 6 %d %d %d %d 6 %d 0 %d{\\p0}",
            px, py, pw - 6, pw, pw, ph, pw - 6, ph, ph, ph - 6),
    }
    for i, tool in ipairs(TOOLS) do
        local b = st.buttons[i]
        local bx, by = b.x, b.y
        local active = (hover == i)
        local bg = active and "{\\1c&H2F4A38&\\alpha&H10&}" or "{\\1c&H181818&\\alpha&H55&}"
        parts[#parts + 1] = string.format("%s{\\an7\\p1\\pos(0,0)}m %d %d l %d %d %d %d %d %d{\\p0}",
            bg, bx, by, bx + TOOL_BTN, by, bx + TOOL_BTN, by + TOOL_BTN, bx, by + TOOL_BTN)
        -- Simge: uosc ikon fontu tek karakter eşlemesi bilinmediği için
        -- numara + kısa etiket kullanıyoruz (font yoksa da okunur kalır).
        parts[#parts + 1] = string.format("{\\an5\\pos(%d,%d)\\fs%d\\b1\\1c&H%s&\\bord1\\3c&H000000&}%d",
            bx + TOOL_BTN / 2, by + TOOL_BTN / 2 + 2, fs, active and "FFFFFF" or "D0D0D0", i)
    end
    if hover and TOOLS[hover] then
        parts[#parts + 1] = string.format("{\\an2\\pos(%d,%d)\\fs%d\\1c&HFFFFFF&\\bord2\\3c&H000000&}%s",
            px + pw / 2, py - 4, math.floor(TOOL_BTN * 0.45), ass_escape(TOOLS[hover].title))
    else
        parts[#parts + 1] = string.format("{\\an2\\pos(%d,%d)\\fs%d\\1c&HBBBBBB&\\bord2\\3c&H000000&}%s",
            px + pw / 2, py - 4, math.floor(TOOL_BTN * 0.40),
            ass_escape("1-9: araç · Esc / sağ tık: kapat · " .. TOOLS[1].title))
    end
    if not tool_ov then
        tool_ov = mp.create_osd_overlay("ass-events")
        tool_ov.z = 1200
    end
    tool_ov.res_x, tool_ov.res_y = osd_size()
    tool_ov.data = table.concat(parts, "\n")
    tool_ov:update()
end

local function tool_hover_at(x, y)
    local st = tool_state
    if not st then return nil end
    for i, b in ipairs(st.buttons) do
        if x >= b.x and x <= b.x + TOOL_BTN and y >= b.y and y <= b.y + TOOL_BTN then
            return i
        end
    end
end

local function tool_run(i)
    local tool = TOOLS[i]
    if not tool then return end
    log("araç şeridi: " .. tool.title)
    local ok, err = pcall(tool.action)
    if not ok then
        log("araç hatası: " .. tostring(err))
        osd("Araç çalıştırılamadı: " .. trunc(tostring(err), 60), 5)
    end
    -- kaydırma/silme gibi işlemler sonrası şerit açık kalsın, içerik güncellensin
    if tool_state then tool_draw() end
end
_G.trsub_tools__run = tool_run

_G.trsub_tools = function(anchor_path)
    if tool_state then  -- açıkken tekrar açma isteği = kapat
        tool_close()
        return
    end
    local geo = tool_geometry()
    local st = { geo = geo, buttons = {}, hover = nil }
    local x = geo.x + TOOL_PAD
    for i = 1, #TOOLS do
        st.buttons[i] = { x = x, y = geo.y + math.floor((TOOL_BAND - TOOL_BTN) / 2) }
        x = x + TOOL_BTN + TOOL_GAP
    end
    geo.buttons = st.buttons   -- anlık görüntü/test erişimi için
    tool_state = st
    tool_draw()
    for i = 1, #TOOLS do
        mp.add_forced_key_binding(tostring(i), "trsub-tool-" .. i, function() tool_run(i) end)
    end
    mp.add_forced_key_binding("ESC", "trsub-tool-esc", tool_close)
    -- imleç hareketi: vurgu + tıklama (fare ile kullanım)
    mp.add_forced_key_binding("MBTN_LEFT", "trsub-t-click", function()
        local pos = mp.get_property_native("mouse-pos")
        local mx = type(pos) == "table" and (pos.x or pos[1]) or nil
        local my = type(pos) == "table" and (pos.y or pos[2]) or nil
        if not mx or not my then return end
        local hit = tool_hover_at(mx, my)
        if hit then tool_run(hit) else tool_close() end
    end)
    dbg("araç şeridi açıldı", geo.x, geo.y, geo.w)
    osd("Araç şeridi: 1-9 tuşları veya fareyle tıkla · Esc kapat", 3)
    return geo
end

mp.register_script_message("trsub-tools-open", function()
    if not tool_state and S.menu_open then
        -- uosc menüsü açıkken şerit açmak ASS katmanlarını üst üste bindirir
        close_menu()
    end
    _G.trsub_tools(active_sub_path())
end)
mp.register_script_message("trsub-tools-close", function() tool_close() end)

-- imleç takibi (hover vurgusu) — yalnızca şerit açıkken abone olur
local tool_last_mouse = nil
mp.observe_property("mouse-pos", "native", function(_, pos)
    if not tool_state then return end
    local mx = type(pos) == "table" and (pos.x or pos[1]) or nil
    local my = type(pos) == "table" and (pos.y or pos[2]) or nil
    if not mx or not my then return end
    local key = tostring(mx) .. ":" .. tostring(my)
    if key == tool_last_mouse then return end
    tool_last_mouse = key
    local hit = tool_hover_at(mx, my)
    if hit ~= tool_state.hover then
        tool_state.hover = hit
        tool_draw()
    end
end)

mp.register_script_message("trsub-menu", toggle_menu)

detect_python(function(ok)
    if ok then
        -- backend sürümünü logla (sessiz)
        run_backend({ cmd = "providers" }, function(data)
            if data and data.ok then dbg("backend v" .. tostring(data.version)) end
        end, false)
    end
end)
log("trsub yüklendi · backend: " .. BACKEND .. " · log: " .. LOG_PATH)
