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
    auto_upgrade = false,          -- açıkken: indirilenden belirgin daha iyi sonuç çıkarsa altyazıyı yükselt
                                   -- (Bazarr mantığı; varsayılan KAPALI — ikinci bir .tr dosyası oluşur)
    auto_upgrade_margin = 10,      -- "daha iyi" sayılması için gereken puan farkı
    auto_sync_below = 0,           -- 0 = kapalı; ör. 60 → puanı bunun altındaysa indirdikten sonra otomatik eşitle
    hide_hi = false,               -- HI (işitme engelli) etiketli sonuçları gizle
    skip_if_tr_exists = true,      -- gömülü/harici Türkçe altyazı zaten varsa arama yapma
    min_duration = 300,            -- bu saniyeden kısa videolarda otomatik arama yapma (fragman/klip)
    close_menu_after_download = true,
    -- siteler (virgülle; sıra = menü sırası)
    providers = "cache,altyazidb,thesubtitledb,opensubtitles,turkcealtyazi,yifysubtitles,gestdown,anizium,subdl,subsource,subtitlecat,subf2m,tvsubtitles,animekalesi,animekalesi_archive",
    machine_translations = true,   -- makine çevirilerini de listele (SubtitleCat, SubDL AI)
    max_results_per_provider = 15,
    -- API anahtarları / oturumlar
    subdl_api_key = "",            -- https://subdl.com/panel/api
    subsource_api_key = "",        -- kişisel anahtar: subsource.net → giriş → Dashboard/Profile → sayfanın EN ALTI
    altyazidb_api_key = "",         -- resmî API: giriş → Profil → "Geliştirici API" sekmesi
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
    -- akıllı sonraki bölüm (isteğe bağlı; varsayılan kapalı)
    next_episode = false,          -- dosya sonunda sıradaki bölüme geçiş düğmesi göster
    next_episode_auto = false,     -- 2. bölüm bittiğinde (son 5 sn) otomatik geçiş sayacı
    next_episode_delay = 5,        -- otomatik geçiş geri sayımı (saniye)
    intro_skip_auto = false,       -- kaydedilmiş intro aralığını otomatik atla
    resume_playback = true,        -- geçmişteki konumdan devam etmeyi menüde öner
    debug = false,
}
options.read_options(o, "trsub")
-- bool ayarlar metin gelebilir ("yes"/"no"); tek yerden yorumla
local function opt_true(v)
    if v == true then return true end
    local t = tostring(v or ""):lower()
    return t == "yes" or t == "true" or t == "1"
end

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
    hide_mt = false,    -- makine çevirisi sonuçlarını listeden gizle (menüden değiştirilir)
    hide_hi = false,    -- HI (işitme engelli) etiketli sonuçları listeden gizle
    upgraded_for = nil, -- bu dosya için otomatik yükseltme bir kez yapıldı
    rows = {},
    click_lines = {},
    uosc_items = {},
    uosc_locals = {},
    uosc_providers = {},
    uosc_status = {},
    uosc_settings = {},
    uosc_prompt = nil,
    pane = "main",     -- "main": arama sonuçları · "settings": ayarlar ve araçlar
    syscheck = nil,    -- sistem kontrolü sonucu (backend system_check)
    syscheck_at = 0,   -- son kontrol zamanı (os.time)
    next_ep = nil,     -- {cmd=..., next_path=..., created_ts=...}
    next_ep_timer = nil,
    next_ep_last_sec = nil,
    status_panel = nil,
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
    sync_started = nil,        -- eşitleme başlangıç zamanı (geçen süre için)
    last_sync_result = nil,    -- son eşitleme özeti (durum paneli)
    last_position = 0,         -- son bilinen oynatma konumu (geçmişe yazılır)
    intro_skipped_this_file = false,
    resume_checked = false,
    next_ep_loading = false,
    next_ep_countdown = nil,
}
-- HI filtresi trsub.conf'tan başlar, menüden anlık değiştirilebilir.
S.hide_hi = opt_true(o.hide_hi)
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

-- Anahtar sayfası tarifi: SubSource anahtarı sitede EN ALtta ve yalnız giriş yapınca
-- görünür; kullanıcıların çoğu bulamıyor, bu yüzden yolu menüde/adım adım gösteriyoruz.
local KEY_HELP = {
    subsource_api_key = {
        url = "https://subsource.net/dashboard/profile",
        site_label = "SubSource profil sayfasını aç",
        steps = {
            "1) subsource.net → sağ üst ‘Sign Up’ ile ücretsiz hesap aç (ya da giriş yap)",
            "2) Giriş yaptıktan sonra sağ üstteki avatar → Dashboard → Profile",
            "3) Açılan sayfada EN ALTA in: ‘API Key’ kutusu (yoksa ‘Create’/‘Generate’)",
            "4) ‘Copy API Key’ → değeri buradaki alana yapıştır",
            "Giriş yapmadan /dashboard adresi ana sayfaya atar — bu yüzden anahtar görünmez",
        },
    },
    subdl_api_key = {
        url = "https://subdl.com/panel/api",
        site_label = "SubDL API panelini aç",
        steps = { "1) subdl.com → üye ol → panele gir", "2) ‘API’ sekmesinden anahtarı kopyala" },
    },
    altyazidb_api = {
        -- /profil 404 veriyor (site DLE'ye geçti): profil /user/<ad>/ ve giriş ister.
        url = "https://altyazidb.com/index.php?do=login",
        site_label = "AltyaziDB giriş sayfasını aç",
        steps = {
            "1) altyazidb.com → üye ol / giriş yap (profil girişsiz açılmaz)",
            "2) Girişten sonra Profil → ‘Geliştirici API’ sekmesi",
            "3) Yeni anahtar oluştur → değeri buradaki alana yapıştır",
        },
    },
    opensubtitles_api_key = {
        url = "https://www.opensubtitles.com/consumers",
        site_label = "OpenSubtitles consumer sayfasını aç",
        steps = { "1) opensubtitles.com → üye ol", "2) ‘Consumers’ → ‘New consumer’ → API anahtarı" },
    },
}

local function prompt_setting(name, prompt, label)
    local help = KEY_HELP[name]
    S.uosc_prompt_help = help and help.url or nil
    local help_text = help and table.concat(help.steps, " · ") or nil
    if UOSC_ACTIVE then
        S.uosc_prompt = { name = name, label = label }
        local items = {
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
        }
        if help then
            items[#items + 1] = {
                title = help.site_label,
                hint = "tarayıcıda aç",
                icon = "open_in_new",
                value = "setting-open-help",
                keep_open = true,
            }
            for i, line in ipairs(help.steps) do
                items[#items + 1] = {
                    title = line,
                    icon = "info_outline",
                    muted = true,
                    selectable = false,
                    separator = (i == 1),
                }
            end
        end
        local menu = {
            type = "trsub-setting",
            title = prompt,
            footnote = help_text
                and (help_text .. " · Değeri yaz, sonra ‘Kaydet’e bas · Esc: iptal")
                or "Yaz/yapıştır · ‘Kaydet ve kaynakları doğrula’ya tıkla veya Enter’a bas · Esc: iptal",
            search_style = "palette",
            search_suggestion = "",
            search_debounce = 0,
            selected_index = 1,
            on_search = "callback",
            callback = { SCRIPT_NAME, "uosc-setting-cb" },
            items = items,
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
    subsource = "https://subsource.net/dashboard/profile",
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
        prompt_setting("subsource_api_key", "SubSource kişisel API anahtarı (subsource.net → giriş → Dashboard/Profile → sayfanın EN ALTI → API Key)", "SubSource API anahtarı")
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
_G.trsub_config_subsource = function() prompt_setting("subsource_api_key", "SubSource kişisel API anahtarı (subsource.net → giriş → Dashboard/Profile → sayfanın EN ALTI → API Key)", "SubSource API anahtarı") end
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
-- Kara liste (Bazarr'dan): kötü senkronlu altyazıyı bir daha önerme.
-- all_items/build_rows/build_uosc_menu bunları tanımlarından önce kullanır.
local is_blacklisted, blacklist_item, blacklist_count, clear_blacklist
local blacklist_entries, blacklist_remove_at, blacklist_remove_key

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
        S.last_sync_result = {
            ok = true,
            summary = string.format("Dosya %+.2f sn kaydırıldı (%d satır)", delta, tonumber(data.shifted) or 0),
            engine = "resync",
            elapsed = 0,
        }
        local sign = delta >= 0 and "+" or ""
        log(string.format("kaydırıldı: %s %s%.2fs (%d satır)", path, sign, delta, data.shifted or 0))
        -- mpv dosyayı yeniden okusun: izi kaldır + tekrar ekle
        local np = norm_path(path)
        for _, t in ipairs(mp.get_property_native("track-list") or {}) do
            if t.type == "sub" and t.external and t["external-filename"] and norm_path(t["external-filename"]) == np then
                pcall(mp.commandv, "sub-remove", tostring(t.id))
            end
        end
        -- İzi kaldırdık; şimdi KESİN olarak yeniden ekle. load_sub, iz listesi
        -- henüz tazelenmediyse "zaten yüklü" sanıp yalnız sid atayabilir ve
        -- altyazı görünmez kalırdı — bu yüzden ekleme garanti edilir.
        local _, added = load_sub(path, "[trsub] " .. trunc(path_basename(path), 40), "tr")
        if not added then
            mp.commandv("sub-add", path, "select", "[trsub] " .. trunc(path_basename(path), 40), "tr")
        end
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
-- Kararlı satır kimliği için küçük hash (Lua 5.1: sayılar double, 2^32 sınırı güvenli).
local function short_hash(text)
    local h = 5381
    local t = tostring(text or "")
    for i = 1, #t do
        h = (h * 33 + t:byte(i)) % 4294967296
    end
    return string.format("%x", h)
end

-- Menüdeki görünürlük filtresi: MT (makine çevirisi) ve HI (işitme engelli)
-- etiketli sonuçlar tek yerden gizlenir; indirme/sayım da aynı kuralı kullanır.
local function hidden_by_filter(it)
    if S.hide_mt and it.machine then return true end
    if S.hide_hi and it.hi then return true end
    return false
end

all_items = function()
    local out = {}
    for _, p in ipairs(enabled_providers()) do
        local r = S.results[p]
        if r and r.results then
            for _, it in ipairs(r.results) do
                if not is_blacklisted(it) and not hidden_by_filter(it) then
                    out[#out + 1] = it
                end
            end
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
ov.data = ""
ov:update()

-- Bu yardımcılar dosyanın ilerisinde tanımlanır; ASS menüsü (uosc yokken)
-- onları burada kullandığı için önce ileri bildirim yapılır.
local sync_status_items, build_extras_menu

local function build_rows()
    local rows = {}
    if S.pane == "sync" then
        for _, it in ipairs(sync_status_items()) do
            rows[#rows + 1] = {
                kind = it.selectable == false and "header" or "action",
                text = tostring(it.title or "") .. (it.hint and ("  · " .. tostring(it.hint)) or ""),
                status = "info", uosc_value = it.value, hint = it.hint,
                icon = it.icon, muted = it.muted, selectable = it.selectable,
            }
        end
        return rows
    elseif S.pane == "settings" then
        -- ASS menüde her grup bir başlık; altındaki ilk 6 eylem satırı listelenir.
        -- uosc menüsünde ise gruplar kendi alt menülerini açar (aynı veri).
        local ex = build_extras_menu()
        for gi, group in ipairs(ex.items or {}) do
            rows[#rows + 1] = { kind = "header", text = tostring(group.title or ""), group_index = gi }
            local shown = 0
            for _, it in ipairs(group.items or {}) do
                shown = shown + 1
                if shown > 6 then break end
                rows[#rows + 1] = {
                    kind = "action",
                    text = string.format("   %s%s", tostring(it.title or ""), it.hint and ("  · " .. tostring(it.hint)) or ""),
                    status = "info", uosc_value = it.value, hint = it.hint, icon = it.icon,
                    group_index = gi,
                }
            end
            if #(group.items or {}) > 6 then
                rows[#rows + 1] = { kind = "header", text = string.format("   … +%d satır (uosc menüsünde tamamı)", #group.items - 6) }
            end
        end
        return rows
    end
    -- ASS yedeği (uosc yokken): her kaynakta ilk 3 sonuç + "+N daha" notu.
    -- uosc menüsünde tamamı "Sonuçlar > kaynak" alt menüsündedir; ASS liste
    -- 240 satıra şişmesin diye burada kısaltılır (kaynak başlıkları korunur).
    for _, p in ipairs(enabled_providers()) do
        local r = S.results[p]
        local label = LABELS[p] or p
        if r then
            label = r.label or label
            local items = {}
            for _, it in ipairs(r.results or {}) do
                if not is_blacklisted(it) and not hidden_by_filter(it) then items[#items + 1] = it end
            end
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
            local shown = 0
            for _, it in ipairs(items) do
                shown = shown + 1
                if shown > 3 then break end
                rows[#rows + 1] = { kind = "item", item = it }
            end
            if #items > 3 then
                rows[#rows + 1] = { kind = "header",
                    text = string.format("   … +%d sonuç (uosc menüsünde tamamı)", #items - 3) }
            end
        elseif S.pending[p] then
            rows[#rows + 1] = { kind = "header", text = label .. "  … aranıyor", status = "pending", empty = true }
        end
    end
    -- ASS menüsünde (uosc yokken) yeni panellere erişim: liste SONUNDA kısayollar
    -- (mevcut satırların konumu ve fare tıklamaları bozulmaz)
    rows[#rows + 1] = { kind = "action", nav = "sync", status = "info",
        text = "⏱ Eşitleme durumu — seçili altyazı · aşama · sonuç (Tab)" }
    rows[#rows + 1] = { kind = "action", nav = "settings", status = "info",
        text = "⚙ Ayarlar ve araçlar — görünüm · gece sesi · bölüm geçişi · işaretler (Shift+Tab)" }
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
-- ASS BGR renk kodları (&HBBGGRR&) — her kaynak kendi renginde (sade tarama).
local PROV_COLORS = {
    cache = "70E890",
    altyazidb = "40B8FF",
    altyazidb_api = "40B8FF",
    thesubtitledb = "FFD466",
    opensubtitles = "FFBA55",
    turkcealtyazi = "6B7BFF",
    yifysubtitles = "FF99DD",
    gestdown = "70EE80",
    anizium = "FF88CC",
    subdl = "D8E248",
    subsource = "60C8FF",
    subtitlecat = "B0B0C0",
    subf2m = "88DDFF",
    tvsubtitles = "FFCC66",
    animekalesi = "FF7777",
    animekalesi_archive = "FF9999",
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

-- ---------------------------------------------------------------------------
-- uyum bilgisi (puan + sürüm/bölüm uyumu) — yalnız bilgilendirme, senkron garantisi yok
-- ---------------------------------------------------------------------------
local FIT_LEVEL = {
    good = { plain = "güçlü", col = "66EE77" },
    ok = { plain = "kısmi", col = "55CCFF" },
    weak = { plain = "zayıf", col = "FFCC66" },
    bad = { plain = "riskli", col = "FF7777" },
}

-- Sürüm/bölüm uyumunu tek satırda okunur biçimde özetler (puanın yanında gösterilir).
local function fit_brief(it)
    local fit = it and it.fit
    if type(fit) ~= "table" then return nil end
    local lvl = FIT_LEVEL[fit.level] or FIT_LEVEL.ok
    local f = {}
    for _, flag in ipairs(fit.flags or {}) do f[flag] = true end
    local parts = {}
    if f.release_exact then parts[#parts + 1] = "sürüm aynı"
    elseif f.release_close then parts[#parts + 1] = "sürüm yakın"
    elseif f.release_diff then parts[#parts + 1] = "sürüm farklı" end
    if f.ep_same then parts[#parts + 1] = "bölüm aynı"
    elseif f.ep_diff then parts[#parts + 1] = "⚠ bölüm farklı"
    elseif f.pack then parts[#parts + 1] = "sezon paketi" end
    if f.hash then parts[#parts + 1] = "hash aynı" end
    if #parts == 0 then
        local line = tostring(fit.lines and fit.lines[1] or "")
        if line == "" then return nil end
        parts[#parts + 1] = trunc(line, 24)
    end
    return table.concat(parts, " · ") .. " (" .. lvl.plain .. ")", lvl.col
end

-- Sonuç satırının alt metnine uyum bilgisini ekler (uzun listeyi boğmadan).
local function fit_subline(it)
    local fit = it and it.fit
    if type(fit) ~= "table" then return nil end
    local line = fit.lines and fit.lines[1] or ""
    local parts = { trunc(line, 34) }
    if #(fit.lines or {}) > 1 then parts[#parts + 1] = trunc(fit.lines[2] or "", 26) end
    if fit.exact_release then parts[#parts + 1] = "✓ birebir sürüm" end
    parts[#parts + 1] = "senkron garantisi değil"
    return table.concat(parts, " · ")
end

-- ---------------------------------------------------------------------------
-- yerel ekstralar: sahne işaretleri, intro aralıkları, izleme geçmişi, favoriler
-- (yalnız ~~/trsub_extras.json dosyasına yazılır; mevcut ayarlara dokunmaz)
-- ---------------------------------------------------------------------------
local EXTRAS_PATH = utils.join_path(CONF_HOME, "trsub_extras.json")

-- İleri bildirim: kara liste yardımcıları (yukarıda tanımlı) bu ikisini çağırır.
local save_extras

local function load_extras()
    if S.extras then return S.extras end
    local ex = { bookmarks = {}, intro = {}, history = {}, favorites = {}, blacklist = {}, scores = {} }
    local f = io.open(EXTRAS_PATH, "r")
    if f then
        local raw = f:read("*a")
        f:close()
        local t = raw and utils.parse_json(raw) or nil
        if type(t) == "table" then
            for _, k in ipairs({ "bookmarks", "intro", "history", "favorites", "blacklist", "scores" }) do
                if type(t[k]) == "table" then ex[k] = t[k] end
            end
        end
    end
    S.extras = ex
    return ex
end

-- Kara liste anahtarı: sağlayıcı + sonuç kimliği (Bazarr "blacklist" mantığı).
-- Girdiler {key=..., label=..., ts=...} tablosudur; eski sürümlerdeki düz
-- metin anahtarlar da okunur (geriye dönük uyum).
local function blacklist_key(it)
    return tostring(it and it.provider or "") .. "|" .. tostring(it and (it.id or it.release) or "")
end

local function bl_entry_key(e)
    if type(e) == "table" then return tostring(e.key or "") end
    return tostring(e or "")
end

blacklist_entries = function()
    local out = {}
    for _, e in ipairs(load_extras().blacklist or {}) do
        out[#out + 1] = {
            key = bl_entry_key(e),
            label = (type(e) == "table" and e.label) or bl_entry_key(e),
        }
    end
    return out
end

is_blacklisted = function(it)
    if not it then return false end
    local key = blacklist_key(it)
    for _, e in ipairs(load_extras().blacklist or {}) do
        if bl_entry_key(e) == key then return true end
    end
    return false
end

blacklist_item = function(it)
    if not it then return end
    local ex = load_extras()
    local key = blacklist_key(it)
    for _, e in ipairs(ex.blacklist or {}) do
        if bl_entry_key(e) == key then return end
    end
    ex.blacklist[#(ex.blacklist or {}) + 1] = {
        key = key,
        label = tostring((it.label or LABELS[it.provider] or it.provider or "?") .. " · "
            .. (it.release or it.title or "?")),
        ts = os.time(),
    }
    save_extras()
end

blacklist_count = function()
    return #(load_extras().blacklist or {})
end

-- Tek girdiyi sil (kara liste yönetimi alt menüsünden) — anahtarla, sırayla değil;
-- böylece menü yenilenmeden iki satıra tıklansa bile yanlış kayıt silinmez.
blacklist_remove_key = function(want_key)
    local ex = load_extras()
    local list = ex.blacklist or {}
    for i, e in ipairs(list) do
        if bl_entry_key(e) == tostring(want_key or "") then
            table.remove(list, i)
            save_extras()
            if type(e) == "table" then return tostring(e.label or e.key or "") end
            return tostring(e or "")
        end
    end
    return nil
end

-- Sıra numarasıyla silme (eski çağrılar için korunur)
blacklist_remove_at = function(idx)
    local ex = load_extras()
    local list = ex.blacklist or {}
    if not list[idx] then return nil end
    local removed = list[idx]
    table.remove(list, idx)
    save_extras()
    if type(removed) == "table" then return tostring(removed.label or removed.key or "") end
    return tostring(removed or "")
end

clear_blacklist = function()
    load_extras().blacklist = {}
    save_extras()
end

save_extras = function()
    local ex = load_extras()
    local f = io.open(EXTRAS_PATH, "w")
    if f then
        f:write(utils.format_json(ex) or "{}")
        f:close()
    end
end

local function media_key()
    local m = S.media
    if not m or not m.path or m.path == "" then return nil end
    return norm_path(m.path)
end

local function extras_for(key)
    local ex = load_extras()
    local bucket = S.extras_bucket or "bookmarks"
    local list = ex[bucket][key]
    if type(list) ~= "table" then
        list = {}
        ex[bucket][key] = list
    end
    return list
end

local function remember_history()
    local key = media_key()
    if not key then return end
    local ex = load_extras()
    local m = S.media or {}
    local entry = { path = m.path, title = m.filename or m.title or "", ts = os.time(),
                    duration = tonumber(m.duration) or 0,
                    pos = S.last_position or 0 }
    local kept = {}
    for _, h in ipairs(ex.history) do
        if h.path and norm_path(h.path) ~= key then kept[#kept + 1] = h end
    end
    table.insert(kept, 1, entry)
    while #kept > 40 do table.remove(kept) end
    ex.history = kept
    save_extras()
end

local function is_favorite(path)
    local key = norm_path(path or "")
    for _, f in ipairs(load_extras().favorites) do
        if norm_path(f.path or "") == key then return true end
    end
    return false
end

local function toggle_favorite()
    local m = S.media
    if not m or not m.path or m.path == "" then osd("Favori için açık bir dosya yok", 3) return end
    local ex = load_extras()
    local key = norm_path(m.path)
    local kept = {}
    local found = false
    for _, f in ipairs(ex.favorites) do
        if norm_path(f.path or "") == key then found = true else kept[#kept + 1] = f end
    end
    if not found then
        table.insert(kept, 1, { path = m.path, title = m.filename or "", ts = os.time() })
        osd("★ Favorilere eklendi: " .. trunc(m.filename or "", 45), 3)
    else
        osd("☆ Favorilerden çıkarıldı: " .. trunc(m.filename or "", 45), 3)
    end
    ex.favorites = kept
    save_extras()
    if S.menu_open then render() end
end

-- Seçili altyazı / ses izini own taramayla bul (find_active_tracks ileride tanımlı).
local function active_track_info()
    local tracks = mp.get_property_native("track-list") or {}
    local sub, audio, a_idx = nil, nil, 0
    for _, t in ipairs(tracks) do
        if t.type == "audio" then
            if t.selected then audio = a_idx end
            a_idx = a_idx + 1
        elseif t.type == "sub" and t.selected then
            sub = t
        end
    end
    return sub, audio, tracks
end

-- Görüntü profili: mpv özelliklerinden mevcut profili tahmin eder.
local function current_view_profile()
    if mp.get_property_number("video-zoom") and (mp.get_property_number("video-zoom") or 0) ~= 0 then return "doldur" end
    if (mp.get_property_number("panscan") or 0) > 0 then return "doldur" end
    if (mp.get_property("video-crop") or "") ~= "" then return "kırpılmış" end
    if (mp.get_property_number("video-scale-y") or 1) ~= 1 or (mp.get_property("keepaspect") or "yes") == "no" then return "uzat" end
    if (mp.get_property("video-aspect-override") or "-1") ~= "-1" then return "uzat" end
    return "orijinal"
end

-- Gece sesi filtresi durumu
local function night_audio_on()
    local af = mp.get_property("af") or ""
    return af:find("trsub_night", 1, true) ~= nil
end

local function set_night_audio(level)
    mp.command("no-osd af remove @trsub_night")
    if not level or level == "off" then
        osd("Gece sesi kapatıldı — orijinal sese dönüldü", 3)
        return
    end
    local presets = {
        soft = "acompressor=threshold=-16dB:ratio=2:attack=20:release=300:makeup=2",
        mid = "acompressor=threshold=-20dB:ratio=3.5:attack=15:release=250:makeup=4",
        strong = "acompressor=threshold=-24dB:ratio=6:attack=10:release=200:makeup=6",
    }
    local params = presets[level] or presets.mid
    mp.command("no-osd af add @trsub_night:" .. params)
    osd("Gece sesi açıldı (" .. (level == "soft" and "hafif" or (level == "strong" and "güçlü" or "orta")) .. ") — orijinale dönmek için menüden kapat", 4)
end

-- ---------------------------------------------------------------------------
-- iki altyazı aynı anda (TR alt · EN üst)
-- ---------------------------------------------------------------------------
local function sub_tracks()
    local out = {}
    for _, t in ipairs(mp.get_property_native("track-list") or {}) do
        if t.type == "sub" then out[#out + 1] = t end
    end
    return out
end

local function secondary_sub_active()
    local sid = tostring(mp.get_property("secondary-sid") or "no")
    return sid ~= "no" and sid ~= "" and mp.get_property_bool("secondary-sub-visibility", false) == true
end

local function track_label(t)
    local lang = (t.lang or ""):upper()
    if lang == "" then lang = "?" end
    local title = t.title or t["external-filename"] or ""
    if title ~= "" then return string.format("%s · %s", lang, trunc(path_basename(title), 28)) end
    return lang .. (t.external and " (harici)" or " (gömülü)")
end

-- Sıradaki (mevcut değilse ilk) ikinci altyazı izi: önce İngilizce, sonra diğer diller.
local function pick_secondary_track(skip_first)
    local primary = tostring(mp.get_property("sid") or "")
    local primary_lang = ""
    local tracks = sub_tracks()
    for _, t in ipairs(tracks) do
        if tostring(t.id) == primary then primary_lang = (t.lang or ""):lower() end
    end
    local english, other
    for _, t in ipairs(tracks) do
        if tostring(t.id) ~= primary then
            local lang = (t.lang or ""):lower()
            if lang:find("en") and not primary_lang:find("en") then
                english = english or t
            else
                other = other or t
            end
        end
    end
    local chosen = english or other
    if skip_first and chosen then
        local cur = tostring(mp.get_property("secondary-sid") or "")
        local list = {}
        for _, t in ipairs(tracks) do
            if tostring(t.id) ~= primary then list[#list + 1] = t end
        end
        for i, t in ipairs(list) do
            if tostring(t.id) == cur then
                return list[(i % #list) + 1]
            end
        end
    end
    return chosen
end

local function apply_secondary(t)
    if not t then
        osd("İkinci altyazı izi yok — önce TR altyazı indir, sonra dene", 5)
        return false
    end
    mp.set_property("secondary-sid", tostring(t.id))
    mp.set_property_bool("secondary-sub-visibility", true)
    if (mp.get_property_number("sub-visibility") == nil) then mp.set_property_bool("sub-visibility", true) end
    -- ana altyazı altta kalsın, ikinci altyazı üstte
    if (mp.get_property_number("secondary-sub-pos") or 100) > 30 then
        mp.set_property_number("secondary-sub-pos", 8)
    end
    mp.set_property_bool("sub-visibility", true)
    osd("İki altyazı açık — " .. track_label(t) .. " üstte, ana altyazı altta", 5)
    return true
end

local function toggle_dual_subs()
    if secondary_sub_active() then
        mp.set_property("secondary-sid", "no")
        mp.set_property_bool("secondary-sub-visibility", false)
        osd("İkinci altyazı kapatıldı — tek altyazıya dönüldü", 3)
        return
    end
    apply_secondary(pick_secondary_track(false))
end

local function cycle_secondary_sub()
    local t = pick_secondary_track(true)
    if t then apply_secondary(t) else osd("Değiştirilecek ikinci altyazı izi yok", 4) end
end

local function swap_sub_positions()
    local a = mp.get_property_number("sub-pos") or 95
    local b = mp.get_property_number("secondary-sub-pos") or 8
    mp.set_property_number("sub-pos", b)
    mp.set_property_number("secondary-sub-pos", a)
    osd(string.format("Altyazı konumları değişti — ana %.0f, ikinci %.0f", b, a), 3)
end

local function set_sub_appearance(prop, delta, min, max, fmt)
    local cur = mp.get_property_number(prop)
    if cur == nil then
        local s = mp.get_property(prop) or ""
        cur = tonumber(s:match("[-%d%.]+")) or 0
    end
    local nv = cur + delta
    if min and nv < min then nv = min end
    if max and nv > max then nv = max end
    mp.set_property_number(prop, nv)
    osd(string.format(fmt or "%s: %s", prop, tostring(nv)), 2)
end

-- ---------------------------------------------------------------------------
-- akıllı sonraki bölüm
-- ---------------------------------------------------------------------------
local function next_episode_available()
    return S.next_ep and S.next_ep.found == true
end

local function describe_next_episode()
    local n = S.next_ep
    if not next_episode_available() then return "sonraki bölüm bulunamadı" end
    local se, ep = tonumber(n.season), tonumber(n.episode)
    if se and ep then
        return string.format("S%02dE%02d · %s", se, ep, trunc(n.filename or "", 42))
    end
    return trunc(n.filename or "", 50)
end

local function refresh_next_episode()
    local m = S.media
    S.next_ep = nil
    if not m or m.is_url or not m.path or m.path == "" or not o.next_episode then return end
    run_backend({ cmd = "next_episode", path = m.path, media = { filename = m.filename, dir = m.dir } }, function(data)
        if data and data.ok and data.found then
            S.next_ep = data
            dbg("sonraki bölüm: " .. tostring(data.filename))
        end
        if S.menu_open and S.pane == "settings" then render() end
    end, false)
end

local function play_next_episode()
    if not next_episode_available() then
        osd("Sonraki bölüm bulunamadı", 3)
        return
    end
    local p = S.next_ep.path
    S.next_ep_countdown = nil
    log("sonraki bölüme geçiliyor: " .. tostring(p))
    osd("Sonraki bölüm açılıyor: " .. trunc(S.next_ep.filename or "", 48), 3)
    mp.commandv("loadfile", p, "replace")
end
_G.trsub_next_episode = play_next_episode

local function next_episode_tick()
    if not o.next_episode_auto or not next_episode_available() then return end
    if S.next_ep_loading then return end
    local dur = tonumber(mp.get_property_number("duration")) or 0
    local pos = tonumber(mp.get_property_number("time-pos")) or 0
    if dur <= 0 or pos <= 0 then return end
    local remain = dur - pos
    local lead = math.max(2, tonumber(o.next_episode_delay) or 5)
    if remain > lead then
        S.next_ep_countdown = nil
        return
    end
    local secs = math.max(0, math.floor(remain + 0.5))
    if S.next_ep_last_sec ~= secs then
        S.next_ep_last_sec = secs
        if secs > 0 then
            osd(string.format("⏭ Sonraki bölüm %d sn sonra: %s · iptal: trsub-next-cancel", secs, describe_next_episode()), 2)
        end
    end
    if remain <= 0.4 then
        S.next_ep_loading = true
        play_next_episode()
    end
end

-- Durum paneli için: aktif altyazı, ses, gecikme, dosya ve son işlem bilgisi.
local function status_snapshot()
    local m = S.media or {}
    local active_sub, audio_ordinal = active_track_info()
    local snap = {
        video = m.filename or "",
        directory = m.dir or "",
        duration = tonumber(m.duration) or 0,
        fps = tonumber(m.fps) or 0,
        sub_title = active_sub and (active_sub.title or active_sub.lang or "") or "",
        sub_lang = active_sub and (active_sub.lang or "") or "",
        sub_file = active_sub and active_sub["external-filename"] or "",
        sub_codec = active_sub and (active_sub.codec or "") or "",
        sub_embedded = active_sub and (active_sub.external ~= true) or false,
        audio = audio_ordinal,
        delay = mp.get_property_number("sub-delay") or 0,
        speed = mp.get_property_number("speed") or 1,
        paused = mp.get_property_bool("pause") or false,
        time = mp.get_time and mp.get_time() or 0,
        downloaded = #(S.downloaded_files or {}),
        results = 0,
        providers = #enabled_providers(),
    }
    local _, count = best_item()
    snap.results = count or 0
    return snap
end

local function fmt_time(sec)
    sec = math.max(0, math.floor(tonumber(sec) or 0))
    local h = math.floor(sec / 3600)
    local m = math.floor((sec % 3600) / 60)
    local s = sec % 60
    if h > 0 then return string.format("%d:%02d:%02d", h, m, s) end
    return string.format("%02d:%02d", m, s)
end

-- ---------------------------------------------------------------------------
-- sistem kontrolü / eşitleme durumu / ayarlar & araçlar — menü bölümleri
-- ---------------------------------------------------------------------------
local function run_system_check(open_panel)
    osd("Sistem kontrol ediliyor… (Python, FFmpeg, motorlar, disk)", 3)
    local m = S.media or {}
    run_backend({
        cmd = "system_check",
        media = { dir = m.dir or "", filename = m.filename or "", is_url = m.is_url == true, path = m.path or "" },
    }, function(data, err)
        if not data or not data.ok then
            osd("Sistem kontrolü başarısız: " .. trunc((data and data.error) or err or "?", 90), 6)
            return
        end
        S.syscheck = data
        S.syscheck_at = os.time()
        local probs = tonumber(data.problems) or 0
        local txt = probs == 0 and "✓ Sistem kontrolü temiz: tüm bileşenler hazır"
            or string.format("Sistem kontrolü: %d uyarı — ayrıntı: Ayarlar ve araçlar > Sistem kontrolü", probs)
        osd(txt, 6)
        log("sistem kontrolü: " .. tostring(probs) .. " uyarı")
        if open_panel and S.menu_open then render() end
    end, false)
end
_G.trsub_system_check = run_system_check

local function syscheck_state_icon(state)
    if state == "ok" then return "check_circle" end
    if state == "error" then return "error_outline" end
    return "warning"
end

local function syscheck_items()
    local items = {}
    local data = S.syscheck
    items[#items + 1] = {
        title = "Sistem kontrolünü çalıştır",
        icon = "troubleshoot",
        value = "sys_run",
        keep_open = true,
        actions = { { name = "run", icon = "troubleshoot", label = "Python, FFmpeg, arşiv araçları, eşitleme motorları, disk alanı ve yazma iznini denetle" } },
    }
    if not data then
        items[#items + 1] = {
            title = "Henüz kontrol yapılmadı",
            hint = "üstteki satıra tıkla",
            icon = "info_outline",
            muted = true,
            selectable = false,
        }
        return items
    end
    if data.python then
        items[#items + 1] = { title = "Python " .. tostring(data.python.version), hint = tostring(data.python.platform), icon = "check_circle", active = true, selectable = false }
    end
    for _, r in ipairs(data.rows or {}) do
        local t = tostring(r.name or "")
        items[#items + 1] = {
            title = t .. " — " .. tostring(r.detail or ""),
            ass_safe_title = string.format("{\\\\fscx92\\\\fscy86}%s\\\\N{\\\\fscx76\\\\fscy72\\\\alpha&H48&}↳ %s",
                uosc_escape(t), uosc_escape(tostring(r.detail or ""))),
            hint = r.state == "ok" and "✓ hazır" or (r.fix ~= "" and trunc(r.fix, 40) or "kontrol et"),
            icon = syscheck_state_icon(r.state),
            muted = r.state == "ok",
            selectable = false,
            keep_open = true,
        }
    end
    if (tonumber(data.problems) or 0) > 0 then
        items[#items + 1] = {
            title = "Uyarıları giderme önerileri satırlarda; eksik araçları kurup yeniden kontrol et",
            icon = "info_outline",
            muted = true,
            selectable = false,
            separator = true,
        }
    end
    return items
end

function sync_status_items()
    local items = {}
    local snap = status_snapshot()
    local syncing = S.syncing == true
    local st = S.sync_state
    local last = S.last_sync_result
    local function row(title, hint, icon, extra)
        local r = { title = title, hint = hint, icon = icon, keep_open = true, selectable = false }
        if extra then for k, v in pairs(extra) do r[k] = v end end
        items[#items + 1] = r
    end
    if snap.sub_title ~= "" or snap.sub_file ~= "" then
        row("Seçili altyazı", snap.sub_file ~= "" and trunc(path_basename(snap.sub_file), 46) or trunc(snap.sub_title, 46),
            snap.sub_embedded and "closed_caption" or "subtitles", { active = true })
    else
        row("Seçili altyazı", "harici altyazı seçili değil", "subtitles_off")
    end
    if snap.sub_lang ~= "" or snap.sub_codec ~= "" then
        row("Dil / biçim", string.upper(snap.sub_lang ~= "" and snap.sub_lang or "?") .. (snap.sub_codec ~= "" and (" · " .. snap.sub_codec) or ""),
            "language")
    end
    row("Ses izi", snap.audio ~= nil and ("#" .. tostring(snap.audio + 1) .. " seçili") or "bilinmiyor", "volume_up")
    row("Gecikme (sub-delay)", string.format("%+.1f sn", snap.delay or 0), "schedule")
    if snap.duration > 0 then
        row("Pozisyon", string.format("%s / %s", fmt_time(mp.get_property_number("time-pos") or 0), fmt_time(snap.duration)), "timer")
    end

    if syncing then
        local started = S.sync_started or (mp.get_time and mp.get_time() or 0)
        local el = math.max(0, math.floor((mp.get_time and mp.get_time() or 0) - started))
        row("⏳ Eşitleme sürüyor", string.format("geçen süre %02d:%02d · aşama: eşitleme motoru (LAPSE/alass)", math.floor(el / 60), el % 60),
            "autorenew", { active = true, bold = true })
        row("İptal", "Alt+S / satır: eşitlemeyi iptal et", "close", { bold = true })
    elseif st then
        row("✓ Son eşitleme", string.format("%s · %s", tostring(st.engine or "?"), trunc(tostring(st.summary or ""), 44)), "check_circle", { active = true })
        if st.synced_path and st.synced_path ~= "" then
            row("Eşitlenmiş dosya", trunc(path_basename(st.synced_path), 50), "description")
        end
        row("↶ Eşitlemeyi geri al", "orijinal altyazıya dön (Alt+Z)", "restart_alt")
    elseif last and last.ok then
        row("Son sonuç", trunc(tostring(last.summary or ""), 56), "check_circle")
    else
        row("Eşitleme yapılmadı", "Alt+S ile başlat veya alttaki satırı seç", "sync")
    end
    if last and last.engines and #last.engines > 0 then
        local tried = {}
        for _, t in ipairs(last.engines) do
            tried[#tried + 1] = string.format("%s %s", tostring(t.engine or "?"), t.ok and "✓" or "✗")
        end
        row("Denenen motorlar", table.concat(tried, " · "), "build")
    end
    row("Sonuç özeti", string.format("%d sonuç · %d kaynak · %d indirilen", snap.results, snap.providers, snap.downloaded), "analytics")
    if next_episode_available() then
        row("Sonraki bölüm", describe_next_episode(), "skip_next")
    end
    return items
end

local COLOR_PRESETS = {
    { name = "Beyaz", color = "#FFFFFF" },
    { name = "Sarı", color = "#FFE066" },
    { name = "Açık mavi", color = "#9AD8FF" },
    { name = "Yeşil", color = "#A8F0B0" },
}

local function appearance_items()
    local items = {}
    local fs = mp.get_property_number("sub-font-size") or 55
    local bs = mp.get_property_number("sub-border-size") or 3
    local pos = mp.get_property_number("sub-pos") or 95
    local override = tostring(mp.get_property("sub-ass-override") or "no")
    local keep_ass = (override == "no" or override == "strip")
    local visible = mp.get_property_bool("sub-visibility", true)
    local color = tostring(mp.get_property("sub-color") or "#FFFFFF")
    local cname = color
    for _, c in ipairs(COLOR_PRESETS) do
        if c.color:lower() == color:lower() then cname = c.name end
    end
    items[#items + 1] = {
        title = "Altyazı boyutu", hint = tostring(fs) .. " · dokun: büyüt", icon = "format_size",
        value = "sub_font_plus", keep_open = true,
        actions = {
            { name = "plus", icon = "add", label = "Boyutu +2 büyüt" },
            { name = "minus", icon = "remove", label = "Boyutu -2 küçült" },
            { name = "reset", icon = "restart_alt", label = "Varsayılan boyut" },
        },
    }
    items[#items + 1] = {
        title = "Kenarlık kalınlığı", hint = string.format("%.1f · dokun: kalınlaştır", bs), icon = "border_all",
        value = "sub_border_plus", keep_open = true,
        actions = {
            { name = "plus", icon = "add", label = "Kenarlığı kalınlaştır" },
            { name = "minus", icon = "remove", label = "Kenarlığı incelt" },
        },
    }
    items[#items + 1] = {
        title = "Konum (alt boşluk)", hint = string.format("%d · dokun: yukarı", math.floor(pos)), icon = "vertical_align_center",
        value = "sub_pos_up", keep_open = true,
        actions = {
            { name = "up", icon = "arrow_upward", label = "Altyazıyı yukarı taşı" },
            { name = "down", icon = "arrow_downward", label = "Altyazıyı aşağı indir" },
            { name = "reset", icon = "restart_alt", label = "Varsayılan konum" },
        },
    }
    items[#items + 1] = {
        title = "Renk: " .. cname, hint = "dokun: sonraki renk", icon = "palette",
        value = "sub_color_cycle", keep_open = true,
        actions = { { name = "cycle", icon = "palette", label = "Renk paletini sıradaki renge çevir" } },
    }
    items[#items + 1] = {
        title = keep_ass and "Anime ASS stillerini koru: AÇIK" or "Anime ASS stillerini koru: KAPALI",
        hint = keep_ass and "altyazının kendi stili kullanılıyor" or "boyut/renk/kenarlık zorlanıyor",
        icon = keep_ass and "check_box" or "check_box_outline_blank",
        value = "sub_ass_keep", keep_open = true, active = keep_ass,
        actions = { { name = "toggle", icon = "style", label = "Anime/ASS altyazıların kendi stilini koru veya zorla değiştir" } },
    }
    items[#items + 1] = {
        title = visible and "Altyazı görünür — gizlemek için tıkla" or "Altyazı gizli — göstermek için tıkla",
        icon = visible and "visibility" or "visibility_off",
        value = "sub_visibility", keep_open = true, active = visible,
        actions = { { name = "toggle", icon = "visibility", label = "Altyazıyı geçici olarak gizle veya göster" } },
    }
    return items
end

local function view_profile_items()
    local cur = current_view_profile()
    local function r(title, value, hint, label)
        return {
            title = title, hint = hint, value = value, active = (cur == value), keep_open = true,
            icon = (cur == value) and "radio_button_checked" or "radio_button_unchecked",
            actions = { { name = value, icon = "aspect_ratio", label = label } },
        }
    end
    local items = {
        r("Orijinal", "orijinal", "kırpma/uzatma yok", "Görüntüyü orijinal oranına döndür"),
        r("Sığdır", "sığdır", "tam görüntü, siyah bar olabilir", "Tüm görüntüyü ekrana sığdır (oran korunur)"),
        r("Doldur", "doldur", "oran korunur, kenarlar kırpılır", "Ekranı doldur; taşan kenarlar kırpılır"),
        r("Uzat", "uzat", "esneterek siyah barları yok eder", "Görüntüyü esneterek ekranı doldur"),
    }
    items[#items + 1] = {
        title = "Otomatik siyah bar kırp",
        hint = "cropdetect",
        icon = "crop",
        value = "profile_autocrop",
        keep_open = true,
        separator = true,
        actions = { { name = "run", icon = "crop", label = "Siyah barları algıla ve kırp (cropdetect)" } },
    }
    return items
end

local function dual_sub_items()
    local tracks = sub_tracks()
    local on = secondary_sub_active()
    local items = {
        {
            title = on and "İki altyazı: AÇIK" or "İki altyazı: KAPALI",
            hint = on and "TR altta · EN üstte" or "aynı anda iki altyazı göster",
            icon = on and "check_box" or "check_box_outline_blank",
            value = "dual_toggle", keep_open = true, active = on,
            actions = { { name = "toggle", icon = "compare", label = "İkinci altyazıyı aç/kapat (TR altta, EN üstte)" } },
        },
        {
            title = "İkinci altyazı izini değiştir",
            hint = "sıradaki dil/iz",
            icon = "swap_horiz",
            value = "dual_cycle", keep_open = true,
            actions = { { name = "cycle", icon = "swap_horiz", label = "İkinci altyazı için başka bir dil/iz seç" } },
        },
        {
            title = "Konumları değiştir (üst ↔ alt)",
            hint = string.format("ana %.0f · ikinci %.0f",
                mp.get_property_number("sub-pos") or 95, mp.get_property_number("secondary-sub-pos") or 8),
            icon = "import_export",
            value = "dual_swap", keep_open = true,
            actions = { { name = "swap", icon = "import_export", label = "Ana ve ikinci altyazının ekran konumlarını takas et" } },
        },
    }
    if #tracks < 2 then
        items[#items + 1] = {
            title = "Şu an tek altyazı izi var — önce Türkçe altyazı indir",
            icon = "info_outline", muted = true, selectable = false,
        }
    else
        for _, t in ipairs(tracks) do
            items[#items + 1] = {
                title = "İz: " .. track_label(t),
                icon = "subtitles",
                value = "dual_pick_" .. tostring(t.id),
                keep_open = true,
                actions = { { name = "pick", icon = "subtitles", label = "Bu izi ikinci altyazı yap" } },
            }
        end
    end
    return items
end

local function night_audio_items()
    local cur = "off"
    local af = mp.get_property("af") or ""
    if af:find("threshold=-24dB", 1, true) then cur = "strong"
    elseif af:find("threshold=-20dB", 1, true) then cur = "mid"
    elseif af:find("trsub_night", 1, true) then cur = "soft" end
    local function r(title, value, label)
        return {
            title = title, value = value, active = (cur == value), keep_open = true,
            icon = (cur == value) and "radio_button_checked" or "radio_button_unchecked",
            actions = { { name = value, icon = "graphic_eq", label = label } },
        }
    end
    return {
        r("Kapalı — orijinal ses", "night_off", "Ses sıkıştırmayı kapat, orijinal sese dön"),
        r("Hafif gece modu", "night_soft", "Gece için hafif dinamik sıkıştırma"),
        r("Orta gece modu", "night_mid", "Diyalogları belirginleştiren orta sıkıştırma"),
        r("Güçlü gece modu", "night_strong", "Sessiz sahneleri çok yükselten güçlü sıkıştırma"),
        {
            title = "Diyalog netleştirme (deneysel)",
            hint = "konuşma bandını hafifçe öne çıkarır",
            icon = "record_voice_over",
            value = "night_dialog",
            keep_open = true,
            separator = true,
            actions = { { name = "run", icon = "record_voice_over", label = "Diyalog netleştirme filtresini uygula" } },
        },
    }
end

local function next_episode_items()
    local on = o.next_episode == true
    local auto = o.next_episode_auto == true
    local items = {
        {
            title = on and "Sonraki bölüm düğmesi: AÇIK" or "Sonraki bölüm düğmesi: KAPALI",
            hint = on and "menüde görünür" or "menüde gizli",
            icon = on and "check_box" or "check_box_outline_blank",
            value = "next_toggle", keep_open = true, active = on,
            actions = { { name = "toggle", icon = "skip_next", label = "Sonraki bölüm düğmesini menüde göster/gizle" } },
        },
        {
            title = auto and "Otomatik geçiş: AÇIK" or "Otomatik geçiş: KAPALI",
            hint = auto and ("son " .. tostring(o.next_episode_delay) .. " sn içinde sayar") or "elle geç",
            icon = auto and "check_box" or "check_box_outline_blank",
            value = "next_auto_toggle", keep_open = true, active = auto,
            actions = { { name = "toggle", icon = "autorenew", label = "Bölüm biterken otomatik geçişi aç/kapat" } },
        },
        {
            title = "Sonraki bölümü şimdi aç",
            hint = describe_next_episode(),
            icon = "skip_next",
            value = "next_now",
            keep_open = true,
            keep_open_when = true,
            active = next_episode_available(),
            actions = { { name = "run", icon = "play_circle_outline", label = "Sonraki bölüm dosyasını hemen aç" } },
        },
        {
            title = "Bölüm sırasını yeniden tara",
            hint = S.next_ep and S.next_ep.filename and trunc(S.next_ep.filename, 40) or "klasördeki dosyaları denetle",
            icon = "refresh",
            value = "next_rescan",
            keep_open = true,
            actions = { { name = "run", icon = "refresh", label = "Klasörü yeniden tara ve doğru sıradaki bölümü bul" } },
        },
        {
            title = "Otomatik geçişi iptal et",
            hint = "bu bölüm için",
            icon = "close",
            value = "next_cancel",
            separator = true,
            keep_open = true,
            actions = { { name = "run", icon = "close", label = "Bu bölüm için otomatik geçiş sayacını iptal et" } },
        },
    }
    return items
end

local function bookmark_items()
    local key = media_key()
    if not key then
        return { { title = "Açık dosya yok", icon = "info_outline", muted = true, selectable = false } }
    end
    S.extras_bucket = "bookmarks"
    local list = extras_for(key)
    S.extras_bucket = nil
    local items = {
        {
            title = "Şu anki zamanı işaretle",
            hint = fmt_time(mp.get_property_number("time-pos") or 0),
            icon = "bookmark_add",
            value = "bm_add",
            keep_open = true,
            actions = { { name = "run", icon = "bookmark_add", label = "Bu sahneyi kaydet; sonradan tek tıkla aç" } },
        },
    }
    if #list == 0 then
        items[#items + 1] = { title = "Henüz sahne işareti yok", icon = "info_outline", muted = true, selectable = false }
    else
        table.sort(list, function(a, b) return (a.t or 0) > (b.t or 0) end)
        local shown = 0
        for i, b in ipairs(list) do
            shown = shown + 1
            if shown > 12 then break end
            items[#items + 1] = {
                title = string.format("★ %s — %s", fmt_time(b.t or 0), trunc(tostring(b.label or ""), 34)),
                hint = "aç",
                icon = "bookmark",
                value = "bm_jump_" .. i,
                keep_open = true,
                actions = {
                    { name = "jump", icon = "play_circle_outline", label = "Bu işarete atla" },
                    { name = "delete", icon = "delete", label = "Sahne işaretini sil" },
                },
            }
        end
        items[#items + 1] = {
            title = "Tüm işaretleri sil",
            icon = "delete_sweep",
            value = "bm_clear",
            separator = true,
            keep_open = true,
            actions = { { name = "run", icon = "delete_sweep", label = "Bu video için tüm sahne işaretlerini kaldır" } },
        }
    end
    return items
end

-- Kaydedilmiş intro aralığı (varsa)
local function intro_range()
    local key = media_key()
    if not key then return nil end
    S.extras_bucket = "intro"
    local range = extras_for(key)
    S.extras_bucket = nil
    local r = range[1] or {}
    local a, b = tonumber(r.start), tonumber(r["end"])
    if a and b and b > a then return a, b end
    return nil
end

-- Bölüm işaretlerinden (chapter) intro/jenerik aralığı çıkar
local function intro_from_chapters()
    local chapters = mp.get_property_native("chapter-list") or {}
    local function find(patterns)
        for i, ch in ipairs(chapters) do
            local t = tostring(ch.title or ""):lower()
            for _, p in ipairs(patterns) do
                if t:find(p, 1, true) then
                    local nxt = chapters[i + 1]
                    if nxt and tonumber(nxt.time) and tonumber(nxt.time) > tonumber(ch.time or 0) then
                        return tonumber(ch.time), tonumber(nxt.time)
                    end
                end
            end
        end
        return nil
    end
    return find({ "intro", "opening", "jenerik", "giriş", "acilis", "açılış" })
end

local function skip_intro_now(silent)
    local a, b = intro_range()
    if not a then
        local ca, cb = intro_from_chapters()
        if ca then a, b = ca, cb end
    end
    if not a or not b then
        if not silent then osd("Önce intro başlangıç ve bitişini işaretle (ya da bölüm işaretleri olsun)", 5) end
        return false
    end
    local cur = tonumber(mp.get_property_number("time-pos")) or 0
    if cur >= b - 0.5 then
        if not silent then osd("İntro zaten geçmiş", 2) end
        return false
    end
    mp.commandv("seek", tostring(b), "absolute")
    if not silent then osd("⏭ İntro atlandı → " .. fmt_time(b), 2) end
    return true
end

local function intro_items()
    local key = media_key()
    if not key then
        return { { title = "Açık dosya yok", icon = "info_outline", muted = true, selectable = false } }
    end
    S.extras_bucket = "intro"
    local range = extras_for(key)
    local r0 = range[1] or {}
    S.extras_bucket = nil
    local now = fmt_time(mp.get_property_number("time-pos") or 0)
    local startt, endt = tonumber(r0.start), tonumber(r0["end"])
    local has = (startt ~= nil and endt ~= nil and endt > startt)
    return {
        { title = "Şu an: " .. now, icon = "timer", muted = true, selectable = false },
        {
            title = "Başlangıcı buraya işaretle",
            hint = has and fmt_time(startt) or "intro başlangıcı",
            icon = "flag",
            value = "intro_start",
            keep_open = true,
            actions = { { name = "run", icon = "flag", label = "İntro başlangıcını mevcut zamana ayarla" } },
        },
        {
            title = "Bitişi buraya işaretle",
            hint = has and fmt_time(endt) or "jenerik bitişi",
            icon = "outlined_flag",
            value = "intro_end",
            keep_open = true,
            actions = { { name = "run", icon = "outlined_flag", label = "İntro bitişini mevcut zamana ayarla" } },
        },
        {
            title = has and string.format("İntroyu atla (%s → %s)", fmt_time(startt), fmt_time(endt)) or "Atla (önce başlangıç/bitiş işaretle)",
            icon = "fast_forward",
            value = "intro_skip",
            active = has,
            keep_open = true,
            actions = { { name = "run", icon = "fast_forward", label = "Kaydedilen intro aralığının sonuna atla" } },
        },
        {
            title = o.intro_skip_auto and "İntroyu otomatik atla: AÇIK" or "İntroyu otomatik atla: KAPALI",
            hint = "her oynatmada",
            icon = o.intro_skip_auto and "check_box" or "check_box_outline_blank",
            value = "intro_auto_toggle",
            active = o.intro_skip_auto,
            keep_open = true,
            actions = { { name = "toggle", icon = "fast_forward", label = "İntro aralığına gelince otomatik atla" } },
        },
        {
            title = "Bölüm işaretlerinden intro bul",
            hint = (intro_from_chapters() and "işaret bulundu" or "chapter yok"),
            icon = "bookmarks",
            value = "intro_from_chapters",
            keep_open = true,
            actions = { { name = "detect", icon = "bookmarks", label = "Bölüm (chapter) başlıklarından intro aralığını çıkar" } },
        },
        {
            title = "Aralığı temizle",
            icon = "delete_sweep",
            value = "intro_clear",
            separator = true,
            keep_open = true,
            actions = { { name = "run", icon = "delete_sweep", label = "Bu video için intro aralığını kaldır" } },
        },
    }
end

local function history_items()
    local ex = load_extras()
    local items = {}
    -- kaldığın yerden devam (bu dosya için kayıtlı pozisyon varsa)
    if o.resume_playback ~= false then
        local key = media_key()
        if key then
            for _, h in ipairs(ex.history) do
                if norm_path(h.path or "") == key and tonumber(h.pos or 0) > 20 then
                    local pos = tonumber(h.pos)
                    items[#items + 1] = {
                        title = string.format("▸ Kaldığın yerden devam et (%s)", fmt_time(pos)),
                        hint = string.format("toplam %s", fmt_time(tonumber(h.duration) or 0)),
                        icon = "play_circle_outline",
                        value = "resume_pos",
                        keep_open = true,
                        bold = true,
                        actions = { { name = "resume", icon = "play_circle_outline", label = "Bu dosyada kaldığın saniyeye atla" } },
                    }
                    break
                end
            end
        end
    end
    items[#items + 1] = {
        title = is_favorite(S.media and S.media.path) and "★ Favorilerden çıkar" or "★ Favorilere ekle",
        icon = "star",
        value = "fav_toggle",
        keep_open = true,
        actions = { { name = "toggle", icon = "star", label = "Bu dosyayı favorilere ekle veya çıkar" } },
    }
    if #ex.favorites > 0 then
        local head = "▸ Favoriler (" .. #ex.favorites .. ")"
        items[#items + 1] = { title = head, icon = "star", bold = true, selectable = false, separator = true }
        for i, f in ipairs(ex.favorites) do
            items[#items + 1] = {
                title = trunc(tostring(f.title or f.path or ""), 52),
                hint = "aç",
                icon = "play_circle_outline",
                value = "hist_open_" .. i,
                keep_open = true,
                actions = {
                    { name = "open", icon = "play_circle_outline", label = "Bu dosyayı aç" },
                    { name = "remove", icon = "delete", label = "Favorilerden çıkar" },
                },
            }
        end
    end
    if #ex.history > 0 then
        local head = "▸ İzleme geçmişi (" .. #ex.history .. ")"
        items[#items + 1] = { title = head, icon = "history", bold = true, selectable = false, separator = true }
        for i, h in ipairs(ex.history) do
            if i > 12 then break end
            local when = os.date("%d.%m %H:%M", tonumber(h.ts) or os.time())
            items[#items + 1] = {
                title = trunc(tostring(h.title or h.path or ""), 50),
                hint = when,
                icon = "play_circle_outline",
                value = "hist_open_" .. (i + 1000),
                keep_open = true,
                actions = { { name = "open", icon = "play_circle_outline", label = "Bu dosyayı yeniden aç" } },
            }
        end
    end
    if #ex.favorites == 0 and #ex.history == 0 then
        items[#items + 1] = { title = "Henüz geçmiş/favori yok — videolar açıldıkça burada görünür", icon = "info_outline", muted = true, selectable = false }
    end
    return items
end

-- Ayarlar menüsündeki bir grup: altındaki satırlar kendi alt menüsünde açılır
-- (uosc iç içe alt menüleri destekler; ana ekran bu yüzden kalabalıklaşmaz).
local function extras_group(title, hint, icon, inner)
    return {
        title = title,
        hint = hint,
        icon = icon,
        bold = true,
        items = inner,
    }
end

function build_extras_menu()
    S.uosc_settings = {}
    local prof = current_view_profile()
    return {
        title = "Ayarlar ve araçlar",
        ass_safe_title = "{\\b1\\1c&HFFD466&}Ayarlar ve araçlar{\\b0}",
        icon = "tune",
        -- Kullanıcı isteği: burada yalnızca ALTYAZI ile ilgili kolaylıklar kalır.
        -- Görüntü profili / gece sesi / sahne işaretleri / intro / izleme geçmişi
        -- mpv tarafına taşındı (input.conf + script-message, uosc.conf düğmeleriyle).
        items = {
            extras_group("Altyazı görünümü", "boyut · renk · kenarlık · konum", "subtitles", appearance_items()),
            extras_group("İki altyazı aynı anda (TR + EN)",
                secondary_sub_active() and "açık" or "kapalı", "compare", dual_sub_items()),
            extras_group("Akıllı sonraki bölüm",
                next_episode_available() and describe_next_episode() or "bölüm bulunamadı", "skip_next", next_episode_items()),
            extras_group("Sistem kontrolü",
                S.syscheck and (tostring(S.syscheck.problems or 0) .. " uyarı") or "kontrolleri çalıştır",
                "troubleshoot", syscheck_items()),
        },
    }
end

local function build_uosc_menu()
    if S.pane == "sync" then
        return {
            title = "Eşitleme durumu",
            footnote = "Aşama · motor · sonuç · süre — Esc: kapat",
            items = sync_status_items(),
        }
    end
    S.uosc_items = {}
    S.uosc_locals = {}
    S.uosc_providers = {}
    local best, total = best_item()
    local title = S.display ~= "" and S.display or (S.media and S.media.filename or "")
    -- Sade alt bilgi: tek satır, ne yapacağını söyler (detay alt menülerde).
    local footnote
    if S.downloading then
        footnote = "⏳ Altyazı indiriliyor…"
    elseif S.running > 0 then
        footnote = string.format("Aranıyor… (%d site) · yazarak filtrele", S.running)
    else
        local errors, skipped = 0, 0
        for _, result in pairs(S.results) do
            if result.status == "error" then errors = errors + 1
            elseif result.status == "skipped" then skipped = skipped + 1 end
        end
        footnote = string.format("%d sonuç · Enter: indir+yükle · Esc: kapat", total)
        if errors + skipped > 0 then
            footnote = footnote .. string.format(" · %d kaynak hatası", errors + skipped)
        end
        local bl = blacklist_count()
        if bl > 0 then footnote = footnote .. string.format(" · %d kara listede", bl) end
    end
    if S.notice and S.notice ~= "" then footnote = S.notice .. " · " .. footnote end

    local items = {}
    if best then
        local blabel = best.label or LABELS[best.provider] or best.provider or "?"
        local bsc = tonumber(best.score) or 0
        local bhint = string.format("[%s] %dp", blabel, bsc)
        local bfit_txt, bfit_col = fit_brief(best)
        if bfit_txt then bhint = bhint .. " · " .. bfit_txt end
        items[#items + 1] = {
            title = "En iyi eşleşme",
            ass_safe_title = "{\\b1\\1c&H70EE80&}⚡ En iyi eşleşme{\\b0}",
            hint = bhint,
            ass_safe_hint = bfit_txt and string.format("{\\1a&H00&\\b1\\1c&H70EE80&}[%s] %dp{\\b0}{\\1a&H24&\\1c&H%s&} · %s",
                uosc_escape(blabel), bsc, bfit_col, uosc_escape(bfit_txt))
                or string.format("{\\1a&H00&\\b1\\1c&H70EE80&}%s{\\b0}", uosc_escape(bhint)),
            -- Tek satırda iki eylem: Enter = indir · ⋯ = ayrıntı / sıradaki / sayfa.
            -- ("Sıradaki sonucu dene" ayrı satır değil, bu kartın eylemi.)
            actions = (function()
                local acts = {
                    { name = "best_details", icon = "info_outline", label = "Uyum ayrıntısını göster: sürüm, kaynak, bölüm — senkron garantisi değildir" },
                }
                if total > 1 then
                    acts[#acts + 1] = { name = "try_next", icon = "skip_next", label = "Senkron/kalite tutmadıysa bir sonraki en iyi altyazıyı indir" }
                end
                if (best.page and best.page ~= "") or (best.url and best.url ~= "") then
                    acts[#acts + 1] = { name = "open_page", icon = "open_in_new", label = "Altyazının sayfasını tarayıcıda aç" }
                end
                if not best.downloaded then
                    acts[#acts + 1] = { name = "blacklist", icon = "block", label = "Bu altyazıyı kara listeye al (bir daha önerme)" }
                end
                return acts
            end)(),
            icon = "bolt",
            bold = true,
            value = "best",
            keep_open = false,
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
        title = "Eşitleme durumu",
        ass_safe_title = "{\\b1\\1c&H70EE80&}Eşitleme durumu{\\b0}",
        hint = S.syncing and "sürüyor…" or "seçili altyazı · aşama · sonuç",
        icon = "sync",
        items = sync_status_items(),
    }
    items[#items + 1] = build_extras_menu()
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
                title = S.hide_hi and "HI altyazılar: GİZLİ (göster)" or "HI (işitme engelli) altyazıları gizle",
                icon = "hearing",
                value = "toggle_hi",
                keep_open = true,
                actions = {
                    { name = "toggle_hi", icon = "hearing", label = "HI etiketli (işitme engelli) altyazıları listeden gizle veya geri getir" },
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
                hint = subsource_ok and "girildi · test et" or "profil sayfasında EN ALTTA · giriş gerekli",
                ass_safe_hint = subsource_ok and "{\\1a&H00&\\1c&H70EE80&}girildi · test et" or "{\\1a&H25&\\1c&H80C8FF&}profil → en alt → API Key",
                icon = "key",
                value = "cfg_subsource",
                keep_open = true,
                actions = {
                    { name = "open_site", icon = "open_in_new", label = "SubSource profil sayfasını aç (giriş yap → sayfanın en altında API Key)" },
                },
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

    -- İndirilen / videonun yanındaki yerel Türkçe altyazılar — tek alt menüde
    -- (ana ekranı şişirmez; satırda 🗑️ sil / klasör eylemleri korunur).
    local locals = local_tr_subs()
    if #locals > 0 then
        local litems = {}
        for _, loc in ipairs(locals) do
            -- Kararlı anahtar: liste sırası değişse de tıklama doğru dosyaya gider.
            local lkey = "local_" .. short_hash(loc.path)
            S.uosc_locals[lkey] = loc.path
            local lhint = loc.active and "✓ AKTİF" or "hazır"
            litems[#litems + 1] = {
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
        items[#items + 1] = {
            title = string.format("İndirilenler (%d)", #locals),
            ass_safe_title = string.format("{\\b1\\1c&H70EE80&}İndirilenler (%d){\\b0}", #locals),
            hint = "videonun yanındaki .tr altyazılar",
            icon = "folder_open",
            items = litems,
        }
    end

    -- Sonuçlar: her kaynak kendi alt menüsünde (ana ekran 10 satırda kalır).
    -- uosc iç içe menüleri destekler; kullanıcı "Sonuçlar > AltyaziDB" açar.
    local idx = 0
    local others = {}
    local results_items = {}
    for _, p in ipairs(enabled_providers()) do
        local r = S.results[p]
        local label = LABELS[p] or p
        local pcol = PROV_COLORS[p] or "40B8FF"
        if r then
            label = r.label or label
            local list = {}
            for _, it in ipairs(r.results or {}) do
                if not is_blacklisted(it) and not hidden_by_filter(it) then
                    list[#list + 1] = it
                end
            end
            if #list > 0 then
                local best_sc = 0
                for _, it in ipairs(list) do
                    if (it.score or 0) > best_sc then best_sc = it.score or 0 end
                end
                local prov_items = {}
                for _, it in ipairs(list) do
                    -- KARARLI anahtar: sıra numarası yerine sağlayıcı + sonuç
                    -- kimliği. Kara listeden bir satır düşünce diğer satırların
                    -- anahtarı kaymaz (tıklama yanlış altyazıyı indirmez).
                    idx = idx + 1
                    local raw_key = tostring(p) .. "-" .. tostring(it.id or it.release or idx)
                    local key = "item_" .. tostring(p) .. "_" .. raw_key:gsub("[^%w]", ""):sub(1, 40)
                    if S.uosc_items[key] then key = key .. "_" .. idx end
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
                    local fit_txt, fit_col = fit_brief(it)
                    if fit_txt then
                        hint_plain = hint_plain .. " · " .. fit_txt
                        hint_ass = hint_ass .. string.format("{\\1a&H30&\\1c&H%s&} · %s", fit_col, uosc_escape(fit_txt))
                        sub_txt = sub_txt .. "  ·  " .. trunc(fit_subline(it) or "", 60)
                        ass_title = string.format(
                            "{\\fscx92\\fscy86}%s\\N{\\fscx76\\fscy72\\alpha&H48&}↳ %s",
                            uosc_escape(main_txt), uosc_escape(sub_txt)
                        )
                    end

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
                    if not it.downloaded then
                        row_actions[#row_actions + 1] = { name = "blacklist", icon = "block", label = "Bu altyazıyı kara listeye al (bir daha önerme)" }
                    end
                    if #row_actions > 0 then row.actions = row_actions end
                    prov_items[#prov_items + 1] = row
                end
                local head_plain = string.format("%s (%d)", label, r.total or #list)
                results_items[#results_items + 1] = {
                    title = head_plain,
                    ass_safe_title = string.format("{\\b1\\1c&H%s&}%s{\\b0}", pcol, uosc_escape(head_plain)),
                    hint = string.format("en iyi %dp", best_sc),
                    ass_safe_hint = string.format("{\\1a&H45&\\1c&H%s&}en iyi %dp", pcol, best_sc),
                    icon = "subtitles",
                    items = prov_items,
                }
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
            results_items[#results_items + 1] = {
                title = label,
                ass_safe_title = string.format("{\\b1\\1c&H%s&}%s{\\b0}", pcol, uosc_escape(label)),
                hint = "aranıyor…",
                ass_safe_hint = "{\\1a&H20&\\1c&H60C8FF&}aranıyor…",
                icon = "spinner",
                muted = true,
                selectable = false,
            }
        end
    end
    -- Kaynak durumu (hata/atlananlar) artık Sonuçlar'ın içinde: ana ekranda
    -- tek satır tasarrufu; tıklayınca ayar/site açma davranışı aynı kalır.
    if #others > 0 then
        results_items[#results_items + 1] = {
            title = string.format("Kaynak durumu (%d)", #others),
            ass_safe_title = "{\\1c&H9AA4B4&}" .. string.format("Kaynak durumu (%d)", #others),
            hint = "hata / atlananlar · tıkla: düzelt",
            icon = "more_horiz",
            items = others,
        }
    end

    -- Kara liste yönetimi: satır satır silme + hepsini temizleme (Bazarr mantığı).
    local bl_items = blacklist_entries()
    if #bl_items > 0 then
        local bl_rows = {}
        for _, e in ipairs(bl_items) do
            bl_rows[#bl_rows + 1] = {
                title = trunc(e.label, 62),
                hint = "kara listede",
                icon = "block",
                value = "bl_" .. short_hash(e.key),
                keep_open = true,
                actions = {
                    { name = "unblacklist", icon = "undo", label = "Kara listeden çıkar (yeniden önerilsin)" },
                },
            }
        end
        bl_rows[#bl_rows + 1] = {
            title = string.format("Tümünü temizle (%d)", #bl_items),
            icon = "restart_alt",
            value = "clear_blacklist",
            keep_open = true,
            actions = {
                { name = "clear_blacklist", icon = "restart_alt", label = "Kara listedeki tüm altyazıları geri getir" },
            },
        }
        results_items[#results_items + 1] = {
            title = string.format("Kara liste (%d)", #bl_items),
            hint = "bir daha önerilmeyenler",
            icon = "block",
            items = bl_rows,
        }
    end
    -- "Sonuçlar" ana menüde tek satır: arama satırından sonra, eşitleme öncesi.
    if #results_items > 0 then
        local results_menu = {
            -- Sonuç yoksa başlık "Kaynaklar" olur (yalnız durum/kara liste var).
            title = total > 0 and string.format("Sonuçlar (%d)", total) or "Kaynaklar",
            ass_safe_title = total > 0 and string.format("{\\b1\\1c&HFFD466&}Sonuçlar (%d){\\b0}", total)
                or "{\\b1\\1c&H9AA4B4&}Kaynaklar{\\b0}",
            hint = total > 0 and "kaynaklara göre gruplanmış" or "sonuç yok · kaynak durumu",
            icon = "subtitles",
            items = results_items,
        }
        local sync_idx = nil
        for k, it in ipairs(items) do
            if it.title == "Eşitleme durumu" then sync_idx = k break end
        end
        if sync_idx then table.insert(items, sync_idx, results_menu)
        else items[#items + 1] = results_menu end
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
    local out_menu = {
        type = "trsub-menu",
        title = "TR Altyazı — " .. trunc(title, 48),
        footnote = footnote,
        -- Arama paleti (command_palette mantığı): yazarak tüm alt menülerde
        -- ara; "YTS" yazınca ilgili sürüm satırları anında filtrelenir.
        search_style = "palette",
        search_submenus = true,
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
    local shown = 0
    for _, r in ipairs(S.rows) do if r.kind == "item" then shown = shown + 1 end end
    local status
    if S.running > 0 then
        status = string.format("aranıyor… %d site bekleniyor", S.running)
    else
        -- Gerçek sonuç sayısı (kaynak başına kısaltmadan ÖNCE); ASS listesi
        -- kaynak başına 3 satır gösterdiği için farkı da yaz.
        local total = 0
        for _, p in ipairs(enabled_providers()) do
            local r = S.results[p]
            for _, it in ipairs((r and r.results) or {}) do
                if not is_blacklisted(it) and not hidden_by_filter(it) then total = total + 1 end
            end
        end
        status = string.format("%d sonuç", total)
        if shown < total then
            status = status .. string.format(" · %d satır (kaynak başına ilk 3)", shown)
        end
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
            local action
            if sel then
                if r.nav then action = "  ↵ Enter: aç"
                elseif r.uosc_value then action = "  ↵ Enter: uygula"
                else action = "  ↵ Enter: çözüm/ayar" end
            else
                action = ""
            end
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
    lines[#lines + 1] = "{\\1c&H888888&}Enter: seç · Tab: eşitleme · Shift+Tab: ayarlar · n: sıradaki · [ ]: kaydır · b: geri al · e: gömülü · O: klasör · Esc: kapat"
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
-- switch_pane dosyanın ilerisinde tanımlanır; tuş bağlamaları onu kullanır.
local switch_pane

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
        if S.pane ~= "main" then switch_pane("main") else _G.trsub_close_menu() end
    end)
    add("TAB", "tab", function() switch_pane(S.pane == "sync" and "main" or "sync") end)
    add("Shift+TAB", "stab", function() switch_pane(S.pane == "settings" and "main" or "settings") end)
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

-- Ekstra panel eylemleri (ayarlar ve araçlar / eşitleme durumu). Menü tanımı
-- tanımlanmadan önce kayıt olmasın diye yalnız somut değerleri işler.
local function handle_extras_activation(ev)
    local val = tostring(ev.value or "")
    local act = tostring(ev.action or "")
    local handled = false
    local function done(new_val)
        if new_val ~= nil then _ = new_val end
        handled = true
    end

    -- sistem kontrolü
    if val == "sys_run" then
        run_system_check(S.menu_open)
        return true
    end

    -- görüntü profilleri: tek yerden crop_stretch'e devredilir (eski W/E/C tuşları aynı kalır)
    if val == "orijinal" or val == "sığdır" or val == "doldur" or val == "uzat" then
        local map = { ["orijinal"] = "orijinal", ["sığdır"] = "sigdir", ["doldur"] = "doldur", ["uzat"] = "uzat" }
        mp.commandv("script-message", "crop_stretch/set_profile", map[val])
        render()
        return true
    elseif val == "profile_autocrop" then
        mp.commandv("script-message", "crop_stretch/toggle_autocrop")
        render()
        return true
    end

    -- altyazı görünümü
    if val == "sub_font_plus" then
        local cur = tonumber(mp.get_property_number("sub-font-size")) or 55
        local nv
        if act == "reset" then
            nv = 55
        elseif act == "minus" then
            nv = math.max(20, cur - 2)
        else
            nv = math.min(120, cur + 2)
        end
        mp.set_property_number("sub-font-size", nv)
        osd(string.format("Altyazı boyutu: %d", math.floor(nv)), 2)
        render()
        return true
    elseif val == "sub_border_plus" then
        mp.set_property("sub-ass-override", act == "toggle" and "strip" or "force")
        local cur = mp.get_property_number("sub-border-size") or 3
        local nv = act == "minus" and math.max(0, cur - 0.5) or math.min(8, cur + 0.5)
        mp.set_property_number("sub-border-size", nv)
        osd(string.format("Kenarlık: %.1f", nv), 2)
        render()
        return true
    elseif val == "sub_pos_up" or val == "sub_pos_down" then
        local cur = mp.get_property_number("sub-pos") or 95
        local nv = act == "down" and math.min(150, cur - 4) or math.max(0, cur + 4)
        if act == "reset" then nv = 95 end
        mp.set_property_number("sub-pos", nv)
        osd(string.format("Altyazı konumu: %d", math.floor(nv)), 2)
        render()
        return true
    elseif val == "sub_color_cycle" then
        local cur = tostring(mp.get_property("sub-color") or "#FFFFFF"):upper()
        local idx = 1
        for i, c in ipairs(COLOR_PRESETS) do
            if c.color:upper() == cur then idx = i end
        end
        local nxt = COLOR_PRESETS[(idx % #COLOR_PRESETS) + 1]
        mp.set_property("sub-color", nxt.color)
        osd("Altyazı rengi: " .. nxt.name, 2)
        render()
        return true
    elseif val == "sub_ass_keep" then
        local cur = tostring(mp.get_property("sub-ass-override") or "no")
        local keep = (cur == "no" or cur == "strip")
        mp.set_property("sub-ass-override", keep and "force" or "no")
        osd(keep and "Anime ASS stilleri artık zorlanacak" or "Anime ASS stilleri korunacak", 3)
        render()
        return true
    elseif val == "sub_visibility" then
        mp.commandv("cycle", "sub-visibility")
        render()
        return true
    end

    -- iki altyazı aynı anda
    if val == "dual_toggle" then
        toggle_dual_subs()
        render()
        return true
    elseif val == "dual_cycle" then
        cycle_secondary_sub()
        render()
        return true
    elseif val == "dual_swap" then
        swap_sub_positions()
        render()
        return true
    elseif val:match("^dual_pick_") then
        local tid = val:match("^dual_pick_(.+)$")
        local chosen
        for _, t in ipairs(sub_tracks()) do
            if tostring(t.id) == tostring(tid) then chosen = t break end
        end
        apply_secondary(chosen)
        render()
        return true
    end

    -- gece sesi
    if val == "night_off" then set_night_audio("off") render() return true
    elseif val == "night_soft" then set_night_audio("soft") render() return true
    elseif val == "night_mid" then set_night_audio("mid") render() return true
    elseif val == "night_strong" then set_night_audio("strong") render() return true
    elseif val == "night_dialog" then
        set_night_audio("mid")
        mp.command("no-osd af add @trsub_dialog:equalizer=f=2500:t=q:w=1.4:g=3")
        osd("Diyalog netleştirme açıldı (gece sesiyle birlikte)", 3)
        render()
        return true
    end

    -- akıllı sonraki bölüm
    if val == "next_toggle" then
        o.next_episode = not o.next_episode
        osd(o.next_episode and "Sonraki bölüm düğmesi açıldı" or "Sonraki bölüm düğmesi kapatıldı", 3)
        render()
        return true
    elseif val == "next_auto_toggle" then
        o.next_episode_auto = not o.next_episode_auto
        if o.next_episode_auto then o.next_episode = true end
        osd(o.next_episode_auto and "Otomatik geçiş açıldı (bölüm sonunda)" or "Otomatik geçiş kapatıldı", 3)
        render()
        return true
    elseif val == "next_now" then
        play_next_episode()
        return true
    elseif val == "next_rescan" then
        refresh_next_episode()
        osd("Klasör taranıyor: sonraki bölüm aranıyor…", 3)
        return true
    elseif val == "next_cancel" or act == "next_cancel" then
        S.next_ep_loading = false
        S.next_ep_countdown = nil
        S.next_ep_last_sec = nil
        osd("Otomatik geçiş bu bölüm için iptal edildi", 3)
        return true
    end

    -- sahne işaretleri
    if val == "bm_add" or act == "bm_add" then
        local key = media_key()
        if key then
            S.extras_bucket = "bookmarks"
            local list = extras_for(key)
            S.extras_bucket = nil
            local t = tonumber(mp.get_property_number("time-pos")) or 0
            table.insert(list, { t = t, label = os.date("%d.%m %H:%M") })
            save_extras()
            osd("★ Sahne işareti eklendi: " .. fmt_time(t), 3)
            render()
        end
        return true
    elseif val:match("^bm_jump_") then
        local idx = tonumber(val:match("^bm_jump_(%d+)$")) or 0
        local key = media_key()
        if key then
            S.extras_bucket = "bookmarks"
            local list = extras_for(key)
            S.extras_bucket = nil
            table.sort(list, function(a, b) return (a.t or 0) > (b.t or 0) end)
            local b = list[idx]
            if b and b.t then
                mp.commandv("seek", tostring(b.t), "absolute")
                osd("→ İşarete atlandı: " .. fmt_time(b.t), 2)
            end
        end
        return true
    elseif val:match("^bm_del_") then
        local idx = tonumber(val:match("^bm_del_(%d+)$")) or 0
        local key = media_key()
        if key then
            S.extras_bucket = "bookmarks"
            local list = extras_for(key)
            S.extras_bucket = nil
            if list[idx] then table.remove(list, idx) save_extras() osd("Sahne işareti silindi", 2) render() end
        end
        return true
    elseif val == "bm_clear" then
        local key = media_key()
        if key then
            local ex = load_extras()
            ex.bookmarks[key] = {}
            save_extras()
            osd("Tüm sahne işaretleri silindi", 2)
            render()
        end
        return true
    end

    -- intro / jenerik
    if val == "intro_start" or val == "intro_end" then
        local key = media_key()
        if key then
            S.extras_bucket = "intro"
            local range = extras_for(key)
            S.extras_bucket = nil
            local cur = range[1] or {}
            cur[val == "intro_start" and "start" or "end"] = tonumber(mp.get_property_number("time-pos")) or 0
            range[1] = cur
            save_extras()
            osd("İntro " .. (val == "intro_start" and "başlangıcı" or "bitişi") .. ": " .. fmt_time(cur[val == "intro_start" and "start" or "end"]), 2)
            render()
        end
        return true
    elseif val == "intro_skip" then
        skip_intro_now(false)
        return true
    elseif val == "intro_auto_toggle" then
        o.intro_skip_auto = not o.intro_skip_auto
        osd(o.intro_skip_auto and "İntro otomatik atlanacak" or "İntro otomatik atlama kapatıldı", 3)
        render()
        return true
    elseif val == "intro_from_chapters" then
        local a, b = intro_from_chapters()
        local key = media_key()
        if a and key then
            S.extras_bucket = "intro"
            local range = extras_for(key)
            S.extras_bucket = nil
            range[1] = { start = a, ["end"] = b }
            save_extras()
            osd(string.format("Bölüm işaretinden intro: %s → %s", fmt_time(a), fmt_time(b)), 4)
            render()
        else
            osd("Bölüm işaretlerinde intro/opening başlığı bulunamadı", 4)
        end
        return true
    elseif val == "intro_clear" then
        local key = media_key()
        if key then
            local ex = load_extras()
            ex.intro[key] = {}
            save_extras()
            osd("İntro aralığı temizlendi", 2)
            render()
        end
        return true
    end

    -- favoriler / geçmiş
    if val == "resume_pos" then
        local key = media_key()
        if key then
            for _, h in ipairs(load_extras().history) do
                if norm_path(h.path or "") == key and tonumber(h.pos or 0) > 20 then
                    mp.commandv("seek", tostring(tonumber(h.pos)), "absolute")
                    osd("▶ Kaldığın yerden devam: " .. fmt_time(tonumber(h.pos)), 3)
                    return true
                end
            end
        end
        osd("Bu dosya için kayıtlı pozisyon yok", 3)
        return true
    elseif val == "fav_toggle" then
        toggle_favorite()
        return true
    elseif val:match("^hist_open_") then
        local idx = tonumber(val:match("^hist_open_(%d+)$")) or 0
        local ex = load_extras()
        local entry
        if idx > 1000 then
            entry = ex.history[idx - 1000]
        else
            entry = ex.favorites[idx]
        end
        if entry and entry.path then
            mp.commandv("loadfile", entry.path, "replace")
            osd("Açılıyor: " .. trunc(tostring(entry.title or entry.path), 48), 3)
        else
            osd("Dosya bulunamadı", 3)
        end
        return true
    elseif val:match("^hist_del_") then
        local idx = tonumber(val:match("^hist_del_(%d+)$")) or 0
        local ex = load_extras()
        if ex.history[idx] then table.remove(ex.history, idx) save_extras() render() end
        return true
    end

    return handled
end

mp.register_script_message("uosc-cb", function(raw)
    local ev = utils.parse_json(raw or "")
    if type(ev) ~= "table" then return end
    if ev.type == "close" then
        S.menu_open = false
        S.pane = "main"
        return
    elseif ev.type == "back" then
        S.pane = "main"
        close_menu()
        return
    end
    if ev.type == "activate" then
        local val = ev.value
        if handle_extras_activation(ev) then
            return
        end
        if val == "best" then
            if ev.action == "try_next" then
                _G.trsub_try_next()
            elseif ev.action == "best_details" then
                local b = best_item()
                if not b then osd("Henüz sonuç yok — önce ara", 3) return end
                local fit = b.fit or {}
                local bits = {}
                for _, line in ipairs(fit.lines or {}) do bits[#bits + 1] = trunc(line, 34) end
                osd(string.format("[%s] %dp · %s · uyum senkron garantisi değildir",
                    b.label or LABELS[b.provider] or b.provider or "?", tonumber(b.score) or 0,
                    table.concat(bits, " · ")), 9)
            elseif ev.action == "open_page" then
                local best_now = best_item()
                local target = best_now and (best_now.page or best_now.url) or nil
                if target and target ~= "" then open_url(target) else osd("Bu sonucun açılacak sayfası yok", 4) end
            elseif ev.action == "blacklist" then
                local best_now = best_item()
                if best_now then
                    blacklist_item(best_now)
                    osd("Kara listeye alındı (bir daha önerilmeyecek): " .. trunc(best_now.release or "?", 45), 4)
                    render()
                end
            else
                _G.trsub_download_best(false)
            end
        elseif val == "try_next" then
            -- geriye dönük: eski menü/tuş bağları doğrudan bu değeri gönderir
            _G.trsub_try_next()
        elseif val == "best_details" then
            local best, total = best_item()
            if not best then osd("Henüz sonuç yok — önce ara", 3) return end
            local label = best.label or LABELS[best.provider] or best.provider or "?"
            local fit = best.fit or {}
            local bits = {}
            for _, line in ipairs(fit.lines or {}) do bits[#bits + 1] = trunc(line, 34) end
            osd(string.format("[%s] %dp · %s · %s", label, tonumber(best.score) or 0,
                table.concat(bits, " · "),
                "uyum senkron garantisi değildir"), 9)
            log("en iyi eşleşme uyumu: " .. tostring(best.release or "") .. " · " .. table.concat(bits, " | "))
        elseif val == "status_panel" then
            S.pane = "sync"
            render()
            osd("Eşitleme durumu paneli — Esc: ana menü", 3)
        elseif val == "try_next" then
            _G.trsub_try_next()
        elseif val == "clear_blacklist" then
            local n = blacklist_count()
            clear_blacklist()
            osd(string.format("Kara liste temizlendi (%d altyazı geri geldi)", n), 4)
            render()
        elseif type(val) == "string" and val:match("^bl_%w+$") then
            local want = val:sub(4)
            if ev.action == "unblacklist" or ev.action == nil or ev.action == "" then
                local target_key, label = nil, nil
                for _, e in ipairs(blacklist_entries()) do
                    if short_hash(e.key) == want then target_key, label = e.key, e.label end
                end
                if target_key and blacklist_remove_key(target_key) then
                    osd("Kara listeden çıkarıldı: " .. trunc(label or "", 45), 4)
                else
                    osd("Kara liste girdisi bulunamadı — menüyü yenile", 4)
                end
                render()
            else
                osd("Kara liste satırı · sağdaki ⋯ ile kaldır", 3)
            end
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
            if ev.action == "open_site" then open_url("https://subsource.net/dashboard/profile") else _G.trsub_config_subsource() end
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
        elseif val == "toggle_hi" then
            S.hide_hi = not S.hide_hi
            S.notice = S.hide_hi and "HI (işitme engelli) altyazılar gizlendi" or "HI altyazılar gösteriliyor"
            osd(S.notice, 3)
            render()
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
            elseif ev.action == "blacklist" then
                blacklist_item(it)
                osd("Kara listeye alındı (bir daha önerilmeyecek): " .. trunc(it.release or "?", 45), 4)
                render()
            else
                download_item(it, false)
            end
        elseif val ~= "" then
            -- Sessiz tıklama olmasın: satır bayatsa (menü yenilenmiş) söyle.
            osd("Bu satır artık geçerli değil — menüyü kapatıp yeniden aç (r: yeniden ara)", 4)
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
        S.uosc_prompt_help = nil
        validate_and_save(pr.name, pr.query or "", pr.label)
        open_menu()
    elseif ev.type == "activate" and ev.value == "setting-open-help" then
        -- anahtar sayfasını tarayıcıda aç; giriş akışı bozulmasın (menü açık kalır)
        if S.uosc_prompt_help then open_url(S.uosc_prompt_help) end
        return
    elseif ev.type == "activate" and ev.value == "setting-cancel" or ev.type == "close" or ev.type == "back" then
        S.uosc_prompt = nil
        S.uosc_prompt_help = nil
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
        if data.created == false then extra = extra .. "  (zaten vardı, üzerine yazılmadı)" end
        if data.overwrite_protected and data.created ~= false then extra = extra .. "  (var olan korundu, yeni ad)" end
        if added == false then extra = extra .. "  (yüklüydü, seçildi)" end
        log("dosya koruması: " .. tostring(data.protection or "?"))
        log("yüklendi: " .. data.path .. extra)
        local msg = "✓ Türkçe altyazı yüklendi: [" .. label .. "] " .. trunc(it.release or "", 45) .. extra
        if data.overwrite_protected or (data.same_content and data.created == false) then
            -- koruma devreye girdiyse neden olduğunu OSD'de açıkça söyle
            S.notice = (data.same_content and "Aynı altyazı zaten vardı; yeni kopya oluşturulmadı"
                        or "Var olan altyazı korundu; yeni dosya farklı adla kaydedildi")
            msg = msg .. " · " .. S.notice
        else
            S.notice = nil
        end
        osd(msg, data.overwrite_protected and 7 or 5)
        -- Puan hafızası: aynı dosya için sonraki aramada "daha iyi var mı" diye
        -- karşılaştırılır (otomatik yükseltme, Bazarr mantığı).
        do
            local key = media_key()
            if key then
                local ex = load_extras()
                local scores = ex.scores or {}
                -- Sınırsız büyümeyi önle: 300 dosyayı geçince haritayı sıfırla
                -- (yalnız "yükseltme" karşılaştırması için tutuluyor).
                local n = 0
                for _ in pairs(scores) do n = n + 1 end
                if n > 300 then scores = {} end
                scores[key] = tonumber(it.score) or 0
                ex.scores = scores
                save_extras()
            end
        end
        -- Eşik altı puan → indirme sonrası otomatik eşitleme (istersen kapat).
        local below = tonumber(o.auto_sync_below) or 0
        if below > 0 and (tonumber(it.score) or 0) < below and not S.syncing then
            osd(string.format("Puan %d < %d · altyazı otomatik eşitleniyor…", math.floor(tonumber(it.score) or 0), math.floor(below)), 5)
            -- 1,5 sn sonra eşitle; bu arada dosya değiştiyse başka videonun
            -- altyazısını eşitlememek için nesil (gen) kontrol edilir.
            local sync_gen = S.gen
            mp.add_timeout(1.5, function()
                if S.gen == sync_gen then pcall(sync_active_subtitle) end
            end)
        end
        if o.close_menu_after_download then close_menu() else render() end
    end, false)
end
_G.trsub_download_item = download_item

function switch_pane(pane)
    S.pane = pane or "main"
    S.sel = 1
    if S.menu_open then render() end
    osd(S.pane == "sync" and "Eşitleme durumu · Esc: ana menü"
        or (S.pane == "settings" and "Ayarlar ve araçlar · Esc: ana menü" or "Ana menü"), 2)
end
_G.trsub_switch_pane = switch_pane

_G.trsub_download_selected = function()
    local r = S.rows[S.sel]
    if r and r.nav then
        switch_pane(r.nav)
        return
    end
    if r and r.kind == "item" then
        download_item(r.item, false)
    elseif r and r.kind == "action" then
        if r.uosc_value then
            -- eşitleme durumu / ayarlar satırları: uosc menüsüyle AYNI eylem kodu
            if handle_extras_activation({ value = r.uosc_value, action = "" }) then
                if S.menu_open then render() end
                return
            end
        end
        provider_action(r.provider, r.result)
    end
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
    -- Otomatik yükseltme: dosyanın yanında zaten Türkçe altyazı var ama yeni
    -- sonuç belirgin biçimde daha iyi puanlıysa onu indir (bir kez / dosya).
    if S.menu_open then render() return end
    do
        local key = media_key()
        local prev = key and (load_extras().scores or {})[key]
        local margin = tonumber(o.auto_upgrade_margin) or 10
        if opt_true(o.auto_upgrade) and o.auto_download == "best" and key and prev and best
            and S.upgraded_for ~= key and has_tr_sub()
            and (tonumber(best.score) or 0) >= (tonumber(prev) or 0) + margin then
            S.upgraded_for = key
            osd(string.format("Daha iyi altyazı bulundu (%d → %d puan) · otomatik yükseltiliyor…",
                math.floor(tonumber(prev) or 0), math.floor(tonumber(best.score) or 0)), 6)
            log(string.format("otomatik yükseltme: %d -> %d (%s)", tonumber(prev) or 0, tonumber(best.score) or 0, tostring(best.release or "?")))
            download_item(best, true)
            return
        end
    end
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
    S.last_sync_result = nil
    S.sync_started = nil
    S.next_ep = nil
    S.intro_skipped_this_file = false
    S.resume_checked = false
    S.next_ep_loading = false
    S.next_ep_last_sec = nil
    S.next_ep_countdown = nil
    S.pane = "main"
    S.media = collect_media()
    refresh_next_episode()
    remember_history()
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
    -- kaldığı yerden devam edebilmek için son pozisyonu geçmişe yaz
    if S.media and S.media.path and S.media.path ~= "" then
        local t = tonumber(mp.get_property_number("time-pos")) or S.last_position or 0
        if t and t > 20 then S.last_position = t end
        remember_history()
    end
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
    S.sync_started = mp.get_time()
    S.last_sync_result = nil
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
                S.last_sync_result = {
                    ok = false,
                    summary = tostring(data.error or "bilinmeyen hata"),
                    engines = data.engines_tried or {},
                    elapsed = tonumber(data.elapsed) or 0,
                }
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
            S.last_sync_result = {
                ok = true,
                summary = tostring(data.summary or "Altyazı eşitlendi"),
                engine = tostring(data.engine or "sync"),
                elapsed = tonumber(data.elapsed) or (mp.get_time() - started),
                engines = data.engines_tried or {},
                offset_ms = data.offset_ms,
            }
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
}
-- NOT: "Altyazı klasörünü aç" ve "Seçili altyazıyı sil" kullanıcı isteğiyle
-- şeritten kaldırıldı (2. ekran görüntüsü). İkisi de menüde duruyor:
-- Diğer işlemler > Altyazı klasörünü aç  /  yerel altyazı satırı > ⋮ > sil.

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
            ass_escape("1-7: araç · Esc / sağ tık: kapat · " .. TOOLS[1].title))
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
    osd("Araç şeridi: 1-7 tuşları veya fareyle tıkla · Esc kapat", 3)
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
-- Konum takibi: geçmiş için son pozisyon + otomatik intro atlama (intra > 0 iken)
mp.add_periodic_timer(2, function()
    if not (S.media and S.media.path and S.media.path ~= "") then return end
    local t = mp.get_time()
    if t and t > 0 then S.last_position = t end
end)

mp.add_periodic_timer(1, function()
    -- akıllı sonraki bölüm
    if o.next_episode_auto and next_episode_available() then next_episode_tick() end
    -- otomatik intro atlama (yalnız bir kez, kaydedilmiş aralık varsa)
    if o.intro_skip_auto and not S.intro_skipped_this_file then
        local t = tonumber(mp.get_property_number("time-pos")) or 0
        local a, b = intro_range()
        if a and b and t >= a and t < b - 1 then
            S.intro_skipped_this_file = true
            skip_intro_now(true)
        elseif not a then
            local ca, cb = intro_from_chapters()
            if ca and t >= ca and t < cb - 1 then
                S.intro_skipped_this_file = true
                skip_intro_now(true)
            end
        end
    end
end)
mp.register_script_message("trsub-next-episode", play_next_episode)
mp.register_script_message("trsub-next-cancel", function()
    S.next_ep_loading = false
    S.next_ep_last_sec = nil
    osd("Otomatik geçiş bu bölüm için iptal edildi", 3)
end)
mp.register_script_message("trsub-system-check", function() run_system_check(false) end)
mp.register_script_message("trsub-status", function()
    S.pane = "sync"
    if UOSC_ACTIVE then
        S.menu_open = true
        local json = utils.format_json(build_uosc_menu())
        if json then
            mp.commandv("script-message-to", "uosc", "open-menu", json, "Eşitleme durumu")
        end
    else
        open_menu()
    end
end)

-- ---------------------------------------------------------------------------
-- mpv tarafına taşınan izleme kolaylıkları (input.conf / uosc.conf düğmeleri)
-- ---------------------------------------------------------------------------
-- Menüde "Ayarlar ve araçlar" yalnızca ALTYAZI ile ilgili kolaylıkları tutar.
-- Altyazıyla ilgisi olmayanlar burada, tek bir script-message üzerinden
-- çalışır:  input.conf  →  script-message trsub-mpv <eylem>
-- Örnek:  Alt+G    script-message trsub-mpv image_fill
--         Alt+N    script-message trsub-mpv night_soft
--         Alt+B    script-message trsub-mpv bookmark_add
--         Alt+I    script-message trsub-mpv intro_skip
local NIGHT_LABELS = { soft = "hafif", mid = "orta", strong = "güçlü" }

local MPV_ACTIONS = {
    -- görüntü profili
    image_original = function() mp.commandv("script-binding", "crop_stretch/reset_all") end,
    image_fit      = function() mp.commandv("script-binding", "crop_stretch/reset_all") end,
    image_fill     = function() mp.commandv("script-binding", "crop_stretch/toggle_crop") end,
    image_stretch  = function() mp.commandv("script-binding", "crop_stretch/toggle_stretch") end,
    image_autocrop = function() mp.commandv("script-binding", "crop_stretch/toggle_autocrop") end,
    image_menu     = function()
        -- aynı seçenekleri uosc menüsü olarak göster (ana menüye girmeden)
        local items = view_profile_items()
        if UOSC_ACTIVE then
            local json = utils.format_json({
                title = "Görüntü profili", type = "trsub-image", items = items,
                footnote = "W kırparak doldur · E uzat · C otomatik kırp · Alt+0 sıfırla",
                -- callback OLMADAN uosc tıklamayı hiçbir yere göndermez (ölü menü).
                callback = { SCRIPT_NAME, "uosc-cb" },
            })
            if json then mp.commandv("script-message-to", "uosc", "open-menu", json, "Görüntü profili") end
        else
            osd("Görüntü: W kırparak doldur · E uzat · C otomatik kırp · Alt+0 sıfırla", 5)
        end
    end,
    -- gece sesi
    night_off    = function() set_night_audio("off") end,
    night_soft   = function() set_night_audio("soft") end,
    night_mid    = function() set_night_audio("mid") end,
    night_strong = function() set_night_audio("strong") end,
    night_toggle = function()
        if night_audio_on() then set_night_audio("off") else set_night_audio("mid") end
    end,
    -- sahne işaretleri
    bookmark_add = function()
        local key = media_key()
        if not key then osd("Açık dosya yok", 3) return end
        S.extras_bucket = "bookmarks"
        local list = extras_for(key)
        S.extras_bucket = nil
        local t = tonumber(mp.get_property_number("time-pos")) or 0
        table.insert(list, { t = t, label = os.date("%d.%m %H:%M") })
        save_extras()
        osd("★ Sahne işareti eklendi: " .. fmt_time(t) .. "  (liste: Ayarlar > Sahne işaretleri)", 3)
    end,
    -- intro / jenerik
    intro_skip = function() skip_intro_now(false) end,
    -- izleme geçmişi ve favoriler
    history = function()
        if UOSC_ACTIVE then
            -- Pane DEĞİŞTİRİLMEZ: bu menü kendi tipinde açılır; pane'i değiştirmek
            -- sonradan açılan ana menüyü ayarlar panelinde bırakıyordu.
            S.menu_open = true
            local json = utils.format_json({
                title = "İzleme geçmişi ve favoriler", type = "trsub-history",
                items = history_items(), footnote = "Son 40 dosya · kaldığın yerden devam · Esc: kapat",
                -- callback yoksa satırlar/ikonlar sessizce ölü kalır (uosc kuralı).
                callback = { SCRIPT_NAME, "uosc-cb" },
            })
            if json then mp.commandv("script-message-to", "uosc", "open-menu", json, "İzleme geçmişi") end
        else
            osd("İzleme geçmişi için uosc gerekli; mpv.conf'ta watch-later açık", 4)
        end
    end,
}

mp.register_script_message("trsub-mpv", function(action)
    local key = tostring(action or ""):gsub("^%s+", ""):gsub("%s+$", ""):lower()
    if key == "" then return end
    local fn = MPV_ACTIONS[key]
    if not fn then
        osd("Bilinmeyen trsub-mpv eylemi: " .. trunc(key, 30), 4)
        return
    end
    local ok, err = pcall(fn)
    if not ok then
        log("trsub-mpv hatası (" .. key .. "): " .. tostring(err))
        osd("Eylem çalıştırılamadı: " .. trunc(tostring(err), 50), 5)
    end
end)

log("trsub yüklendi · backend: " .. BACKEND .. " · log: " .. LOG_PATH)
