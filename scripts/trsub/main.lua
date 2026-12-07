--[[
trsub — mpv / mpv.net için otomatik Türkçe altyazı bulucu
===========================================================
Dosya açıldığında arka planda tüm Türkçe altyazı sitelerini (turkcealtyazi, planetdp,
SubDL, OpenSubtitles, Podnapisi, Onsraman, SubtitleCat + yerel paket önbelleği) paralel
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
    providers = "cache,altyazidb,anisub,opensubtitles,turkcealtyazi,subtitlecat,subdl,podnapisi,onsraman,planetdp",
    machine_translations = true,   -- makine çevirilerini de listele (SubtitleCat, SubDL AI)
    max_results_per_provider = 15,
    -- API anahtarları (ücretsiz)
    subdl_api_key = "",            -- https://subdl.com/panel/api
    opensubtitles_api_key = "",    -- https://www.opensubtitles.com/consumers
    opensubtitles_username = "",
    opensubtitles_password = "",
    anisub_base_url = "https://anisub.co",
    -- ağ
    proxy = "",                    -- örn. http://127.0.0.1:8080  (BTK engeli için)
    http_timeout = 15,
    search_timeout = 45,           -- tüm arama için üst sınır (saniye)
    -- kayıt
    save_next_to_video = true,     -- false ise ~~/trsub_cache/subs/ altına kaydeder
    -- python
    python_path = "",              -- boş: otomatik bul (python / py -3 / python3). Konsol penceresi açılıyorsa: pythonw
    -- görünüm
    font_size = 20,
    max_rows = 14,
    -- kısayollar
    key_menu = "ctrl+t",
    key_research = "ctrl+T",
    key_best = "ctrl+alt+t",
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
    local d = mp.get_script_directory()
    if d and d ~= "" then return d end
    local src = debug.getinfo(1, "S").source:sub(2)
    return src:match("^(.*)[/\\]") or "."
end

local SCRIPT_DIR = script_dir()
local BACKEND = utils.join_path(utils.join_path(SCRIPT_DIR, "backend"), "trsub.py")
local CONF_HOME = mp.command_native({ "expand-path", "~~home/" })
local CACHE_DIR = utils.join_path(CONF_HOME, "trsub_cache")
local LOG_PATH = utils.join_path(CONF_HOME, "trsub.log")

local function log(...)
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
local UOSC_ACTIVE = false
mp.register_script_message("uosc-version", function(ver)
    UOSC_ACTIVE = true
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
    rows = {},
    uosc_items = {},
    downloading = false,
    timeout_timer = nil,
}
local PY = nil
local LABELS = {
    cache = "Yerel önbellek", altyazidb = "AltyaziDB", anisub = "AniSub", turkcealtyazi = "TürkçeAltyazı",
    planetdp = "PlanetDP", subdl = "SubDL", opensubtitles = "OpenSubtitles", onsraman = "Onsraman",
    podnapisi = "Podnapisi", subtitlecat = "SubtitleCat",
}

local function enabled_providers()
    return split(o.providers, ",")
end

local function backend_config()
    return {
        subdl_api_key = o.subdl_api_key,
        opensubtitles_api_key = o.opensubtitles_api_key,
        opensubtitles_username = o.opensubtitles_username,
        opensubtitles_password = o.opensubtitles_password,
        anisub_base_url = o.anisub_base_url,
        proxy = o.proxy,
        http_timeout = o.http_timeout,
        machine_translations = o.machine_translations and "yes" or "no",
        max_results_per_provider = o.max_results_per_provider,
        save_next_to_video = o.save_next_to_video and "yes" or "no",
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
local function all_items()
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
            rows[#rows + 1] = { kind = "header", text = head, status = r.status, empty = (#items == 0) }
            for _, it in ipairs(items) do rows[#rows + 1] = { kind = "item", item = it } end
        elseif S.pending[p] then
            rows[#rows + 1] = { kind = "header", text = label .. "  … aranıyor", status = "pending", empty = true }
        end
    end
    return rows
end

local function item_indices()
    local idx = {}
    for i, r in ipairs(S.rows) do if r.kind == "item" then idx[#idx + 1] = i end end
    return idx
end

local function clamp_sel()
    local idx = item_indices()
    if #idx == 0 then S.sel = 0 return end
    if S.sel_item then
        for _, i in ipairs(idx) do
            if S.rows[i].item == S.sel_item then S.sel = i return end
        end
    end
    if S.sel == 0 then S.sel = idx[1] S.sel_item = S.rows[S.sel].item return end
    -- seçili satır item değilse en yakın item'a kay
    if S.rows[S.sel] and S.rows[S.sel].kind == "item" then return end
    for _, i in ipairs(idx) do if i >= S.sel then S.sel = i S.sel_item = S.rows[i].item return end end
    S.sel = idx[#idx]
    S.sel_item = S.rows[S.sel].item
end

-- ---------------------------------------------------------------------------
-- uosc yerel tıklanabilir menü (uosc kuruluysa otomatik kullanılır)
-- ---------------------------------------------------------------------------
local function uosc_item_hint(it)
    local parts = {}
    parts[#parts + 1] = string.format("%dp", tonumber(it.score) or 0)
    if it.fps then parts[#parts + 1] = tostring(it.fps) .. "fps" end
    if it.author and it.author ~= "" then parts[#parts + 1] = trunc(it.author, 16) end
    if it.season or it.episode then
        parts[#parts + 1] = string.format("S%02dE%02d", tonumber(it.season) or 0, tonumber(it.episode) or 0)
    end
    local flags = {}
    if it.pack then flags[#flags + 1] = "PAKET" end
    if it.hi then flags[#flags + 1] = "HI" end
    if it.machine then flags[#flags + 1] = "MT" end
    if it.hash_match then flags[#flags + 1] = "HASH" end
    if it.browser_only then flags[#flags + 1] = "TARAYICI" end
    if it.downloaded then flags[#flags + 1] = "✓" end
    if #flags > 0 then parts[#parts + 1] = "[" .. table.concat(flags, ",") .. "]" end
    return table.concat(parts, " · ")
end

local function build_uosc_menu()
    S.uosc_items = {}
    local best, total = best_item()
    local title = S.display ~= "" and S.display or (S.media and S.media.filename or "")
    local footnote
    if S.downloading then
        footnote = "⏳ Altyazı indiriliyor ve yükleniyor…"
    elseif S.running > 0 then
        footnote = string.format("Aranıyor… (%d site bekleniyor) · Tıkla: indir+yükle", S.running)
    else
        footnote = string.format("%d sonuç · Tıkla: indir+yükle · Sağ ikon: sayfayı aç", total)
    end

    local items = {}
    if best then
        items[#items + 1] = {
            title = "En iyi eşleşmeyi indir & yükle",
            hint = string.format("[%s] %dp", best.label or LABELS[best.provider] or best.provider or "?", tonumber(best.score) or 0),
            icon = "bolt",
            bold = true,
            value = "best",
            keep_open = false,
        }
    end
    items[#items + 1] = {
        title = "Elle başlık ara…",
        hint = "Film / Dizi / Anime adı yaz",
        icon = "search",
        value = "manual",
        keep_open = true,
    }
    items[#items + 1] = {
        title = "Yeniden ara",
        hint = S.running > 0 and "aranıyor…" or "Tüm siteleri tekrar tara",
        icon = "refresh",
        value = "research",
        keep_open = true,
    }

    local idx = 0
    local others = {}
    local first_section = true
    for _, p in ipairs(enabled_providers()) do
        local r = S.results[p]
        local label = LABELS[p] or p
        if r then
            label = r.label or label
            local list = r.results or {}
            if #list > 0 then
                items[#items + 1] = {
                    title = string.format("%s (%d)", label, r.total or #list),
                    icon = "subtitles",
                    bold = true,
                    selectable = false,
                    separator = first_section,
                }
                first_section = false
                for _, it in ipairs(list) do
                    idx = idx + 1
                    local key = "item_" .. idx
                    S.uosc_items[key] = it
                    local ico = "subtitles"
                    if it.downloaded then ico = "check_circle"
                    elseif it.browser_only then ico = "open_in_browser"
                    elseif it.pack then ico = "inventory_2" end
                    local row = {
                        title = trunc(it.release or it.title or "?", 70),
                        hint = uosc_item_hint(it),
                        icon = ico,
                        active = it.downloaded == true,
                        value = key,
                        keep_open = not o.close_menu_after_download,
                    }
                    if (it.page and it.page ~= "") or (it.url and it.url ~= "") then
                        row.actions = { { name = "open_page", icon = "open_in_new", label = "Sayfayı tarayıcıda aç" } }
                    end
                    items[#items + 1] = row
                end
            else
                local st = "sonuç yok"
                local ico = "remove_circle_outline"
                if r.status == "error" then
                    st = trunc(r.error or "hata", 55)
                    ico = "error_outline"
                elseif r.status == "skipped" then
                    st = trunc(r.note or "atlandı", 55)
                    ico = "info_outline"
                end
                others[#others + 1] = {
                    title = label,
                    hint = st,
                    icon = ico,
                    muted = true,
                    selectable = false,
                }
            end
        elseif S.pending[p] then
            items[#items + 1] = {
                title = label,
                hint = "aranıyor…",
                icon = "hourglass_top",
                muted = true,
                selectable = false,
                separator = first_section,
            }
            first_section = false
        end
    end

    if total == 0 and S.running == 0 then
        items[#items + 1] = {
            title = "Sonuç bulunamadı — 'Elle başlık ara' ile farklı ad dene",
            icon = "sentiment_dissatisfied",
            muted = true,
            selectable = false,
            separator = true,
        }
    end
    if #others > 0 then
        items[#items + 1] = {
            title = string.format("Diğer kaynaklar (%d)", #others),
            hint = "durum / atlananlar",
            icon = "more_horiz",
            muted = true,
            separator = true,
            items = others,
        }
    end

    return {
        type = "trsub-menu",
        title = "TR Altyazı — " .. trunc(title, 48),
        footnote = footnote,
        search_style = "on_demand",
        callback = { SCRIPT_NAME, "uosc-cb" },
        items = items,
    }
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
        title = "TR Altyazı Ara (ör. Ballerina 2025 / Severance S02E07)",
        footnote = "Başlığı yazıp Enter'a bas",
        search_style = "palette",
        search_submit = true,
        search_suggestion = default,
        callback = { SCRIPT_NAME, "uosc-search-cb" },
        items = {},
    }
    local json = utils.format_json(menu)
    if json then
        S.menu_open = false
        mp.commandv("script-message-to", "uosc", "open-menu", json)
    end
end

local function render()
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
        if r.kind == "header" then
            local col = (r.status == "error") and "&H5050FF&" or ((r.status == "skipped" or r.status == "pending" or r.empty) and "&H999999&" or "&HFFB060&")
            lines[#lines + 1] = string.format("{\\b1}{\\1c%s}▸ %s{\\b0}", col, ass_escape(r.text))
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
    lines[#lines + 1] = "{\\1c&H888888&}Enter: indir+yükle · o: sayfayı aç · a: en iyisi · r: yeniden ara · /: elle ara · Esc: kapat"
    if S.downloading then lines[#lines + 1] = "{\\1c&H00D7FF&}⏳ indiriliyor…" end

    local text = string.format("{\\an7}{\\fs%d}{\\bord1.5}{\\shad0}{\\3c&H000000&}{\\pos(20,20)}", fs) .. table.concat(lines, "\\N")
    ov.data = text
    ov:update()
end

local function move(delta)
    local idx = item_indices()
    if #idx == 0 then return end
    local cur = 1
    for k, i in ipairs(idx) do if i == S.sel then cur = k break end end
    cur = math.max(1, math.min(#idx, cur + delta))
    S.sel = idx[cur]
    S.sel_item = S.rows[S.sel].item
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
    add("ENTER", "enter", function() _G.trsub_download_selected() end)
    add("KP_ENTER", "kpenter", function() _G.trsub_download_selected() end)
    add("o", "open", function() _G.trsub_open_selected() end)
    add("a", "best", function() _G.trsub_download_best(false) end)
    add("r", "research", function() _G.trsub_start_search(true) end)
    add("/", "manual", function() _G.trsub_manual_search() end)
    add("ESC", "esc", function() _G.trsub_close_menu() end)
    add("q", "q", function() _G.trsub_close_menu() end)
end
local function unbind_menu_keys()
    for _, n in ipairs(KEYS) do mp.remove_key_binding(n) end
    KEYS = {}
end

local function close_menu()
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

mp.register_script_message("uosc-cb", function(raw)
    local ev = utils.parse_json(raw or "")
    if type(ev) ~= "table" then return end
    if ev.type == "close" then
        S.menu_open = false
        return
    end
    if ev.type == "activate" then
        local val = ev.value
        if val == "best" then
            _G.trsub_download_best(false)
        elseif val == "research" then
            S.display = ""
            _G.trsub_start_search(true)
        elseif val == "manual" then
            uosc_open_manual_search()
        elseif type(val) == "string" and S.uosc_items[val] then
            local it = S.uosc_items[val]
            if ev.action == "open_page" then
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
        local q = tostring(ev.query or ""):gsub("^%s+", ""):gsub("%s+$", "")
        if q ~= "" then
            S.display = ""
            _G.trsub_start_search(true, q)
            open_menu()
        end
    end
end)

-- ---------------------------------------------------------------------------
-- indirme
-- ---------------------------------------------------------------------------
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
            osd("İndirme hatası: " .. trunc(e, 90) .. ((it.page and it.page ~= "") and "  (o: sayfayı aç)" or ""), 7)
            render()
            return
        end
        local title = string.format("[trsub] %s · %s", label, trunc(it.release or "", 40))
        mp.commandv("sub-add", data.path, "select", title, "tr")
        it.downloaded = true
        local extra = ""
        if (data.pack_cached or 0) > 1 then extra = string.format("  (+%d bölüm önbelleğe alındı)", data.pack_cached) end
        if data.created == false then extra = extra .. "  (zaten vardı)" end
        log("yüklendi: " .. data.path .. extra)
        osd("✓ Türkçe altyazı yüklendi: [" .. label .. "] " .. trunc(it.release or "", 45) .. extra, 5)
        if o.close_menu_after_download then close_menu() else render() end
    end, false)
end
_G.trsub_download_item = download_item

_G.trsub_download_selected = function()
    local r = S.rows[S.sel]
    if r and r.kind == "item" then download_item(r.item, false) end
end
_G.trsub_open_selected = function()
    local r = S.rows[S.sel]
    if r and r.kind == "item" then open_url(r.item.page or r.item.url) end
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

local function start_search(force, title_override)
    if not S.media or S.media.path == "" then
        S.media = collect_media()
        if S.media.path == "" then osd("Açık bir dosya yok", 2) return end
    end
    detect_python(function(ok)
        if not ok then
            osd("Python bulunamadı — python.org'dan kur ('Add to PATH' işaretle) veya trsub.conf: python_path=", 8)
            return
        end
        abort_all()
        S.gen = S.gen + 1
        local gen = S.gen
        S.results = {}
        S.query = nil
        S.display = ""
        S.sel_item = nil
        S.searched = true
        local provs = enabled_providers()
        local media = {}
        for k, v in pairs(S.media) do media[k] = v end
        if title_override and title_override ~= "" then media.title_override = title_override end
        S.running = #provs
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
            end, true)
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
                start_search(true, text)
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
    S.searched = false
    S.downloading = false
    S.sel = 1
    S.sel_item = nil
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
        start_search(false)
    end)
end)

mp.register_event("end-file", function()
    abort_all()
    close_menu()
end)

mp.add_key_binding(o.key_menu, "menu", toggle_menu)
mp.add_key_binding(o.key_research, "research", function()
    S.display = ""
    start_search(true)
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
    start_search(true, text)
    open_menu()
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
