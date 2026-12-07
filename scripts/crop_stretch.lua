-- crop_stretch.lua
-- Siyah Bar Kirpma, Dikey Uzatma (Alt-Uste Yapistirma) ve Orantili Doldurma

local mp = require 'mp'

local is_stretched = false
local is_cropped = false
local cropdetect_active = false
local cropdetect_label = "crop_stretch_detect"

-- 1. UZATMA: Alt ve Uste Dikey Esneterek Yapistir (Siyah barlari yukari-asagi iterek yok eder)
function toggle_stretch()
    if not is_stretched then
        mp.set_property_number("video-scale-y", 1.34)
        mp.set_property("video-aspect-override", "16:9")
        mp.set_property("keepaspect", "no")
        is_stretched = true
        mp.osd_message("Ekrana Uzatildi (Alt ve Uste Yapistirildi)", 2)
    else
        mp.set_property_number("video-scale-y", 1.0)
        mp.set_property("video-aspect-override", "-1")
        mp.set_property("keepaspect", "yes")
        is_stretched = false
        mp.osd_message("Orijinal Boyuta Dondu (Uzatma Kapali)", 2)
    end
end

-- 2. KIRPARAK DOLDURMA: Orantili Zoom ile Siyah Barlari Kesip Ekrani Doldur (Goruntu bozulmaz)
function toggle_crop()
    if not is_cropped then
        mp.set_property_number("video-zoom", 0.34)
        mp.set_property_number("panscan", 1.0)
        is_cropped = true
        mp.osd_message("Kirparak Dolduruldu (Orantili Zoom)", 2)
    else
        mp.set_property_number("video-zoom", 0.0)
        mp.set_property_number("panscan", 0.0)
        is_cropped = false
        mp.osd_message("Orijinal Boyuta Dondu (Kirpma Kapali)", 2)
    end
end

-- 3. OTOMATIK SIYAH BAR TESPITI (CROP): ffmpeg cropdetect ile siyah pikselleri kirp
function toggle_autocrop()
    local current_crop = mp.get_property("video-crop", "")
    if current_crop ~= "" then
        mp.set_property("video-crop", "")
        mp.osd_message("Siyah Bar Kirpma Kaldirildi", 2)
        return
    end

    if cropdetect_active then
        mp.osd_message("Zaten taraniyor...", 1)
        return
    end

    cropdetect_active = true
    mp.osd_message("Siyah barlar tespit ediliyor...", 1.5)

    local hwdec_cur = mp.get_property("hwdec-current", "no")
    local old_hwdec = nil
    if hwdec_cur ~= "no" and not hwdec_cur:find("-copy$") then
        old_hwdec = mp.get_property("hwdec")
        mp.set_property("hwdec", "no")
    end

    mp.command(string.format("no-osd vf pre @%s:cropdetect=limit=24/255:round=2:reset=0", cropdetect_label))

    mp.add_timeout(1.0, function()
        local meta = mp.get_property_native("vf-metadata/" .. cropdetect_label)
        mp.command(string.format("no-osd vf remove @%s", cropdetect_label))
        cropdetect_active = false
        if old_hwdec then
            mp.set_property("hwdec", old_hwdec)
        end

        if meta and meta["lavfi.cropdetect.w"] and meta["lavfi.cropdetect.h"] then
            local w = tonumber(meta["lavfi.cropdetect.w"])
            local h = tonumber(meta["lavfi.cropdetect.h"])
            local x = tonumber(meta["lavfi.cropdetect.x"])
            local y = tonumber(meta["lavfi.cropdetect.y"])
            local orig_h = mp.get_property_native("height") or h

            if (y and y > 0) or (h and h < orig_h) then
                local crop_str = string.format("%sx%s+%s+%s", w, h, x, y)
                mp.set_property("video-crop", crop_str)
                mp.osd_message("Otomatik Kirpildi: " .. w .. "x" .. h, 2)
            else
                mp.osd_message("Siyah bar bulunamadi (Zaten tam ekran)", 2)
            end
        else
            mp.osd_message("Tespit verisi alinamadi", 2)
        end
    end)
end

-- 4. HER SEYI SIFIRLA
function reset_all()
    mp.set_property("video-crop", "")
    mp.set_property_number("video-scale-y", 1.0)
    mp.set_property_number("video-scale-x", 1.0)
    mp.set_property_number("video-zoom", 0.0)
    mp.set_property_number("panscan", 0.0)
    mp.set_property("video-aspect-override", "-1")
    mp.set_property("keepaspect", "yes")
    mp.set_property_number("video-pan-x", 0.0)
    mp.set_property_number("video-pan-y", 0.0)
    is_stretched = false
    is_cropped = false
    mp.osd_message("Goruntu Sifirlandi", 2)
end

-- Yeni dosya acildiginda durumlari sifirla
mp.register_event("file-loaded", function()
    is_stretched = false
    is_cropped = false
end)

-- 5. GÖRÜNTÜ PROFİLLERİ ------------------------------------------------
-- Mevcut butonlar (uzat / kırp / otomatik kırp) AYNEN duruyor.
-- Bu katman üstlerine "orijinal / sığdır / doldur / uzat" adında tek geçişli
-- profiller ekler; trsub menüsünden çağrılır.
local VIEW_PROFILES = { "original", "fit", "fill", "stretch" }
local VIEW_LABELS = {
    original = "Orijinal (kırpma yok)",
    fit      = "Sığdır (siyah barlar)",
    fill     = "Doldur (orantılı zoom)",
    stretch  = "Uzat (ekrana yapıştır)",
}

local function apply_profile(name)
    name = tostring(name or ""):lower()
    if name == "" or name == "original" then
        reset_all()
        mp.osd_message("Goruntu: Orijinal", 2)
        return "original"
    elseif name == "fit" then
        reset_all()
        mp.osd_message("Goruntu: Sigdir (siyah barlar)", 2)
        return "fit"
    elseif name == "fill" then
        reset_all()
        mp.set_property_number("video-zoom", 0.34)
        mp.set_property_number("panscan", 1.0)
        is_cropped = true
        mp.osd_message("Goruntu: Doldur", 2)
        return "fill"
    elseif name == "stretch" then
        reset_all()
        mp.set_property_number("video-scale-y", 1.34)
        mp.set_property("video-aspect-override", "16:9")
        mp.set_property("keepaspect", "no")
        is_stretched = true
        mp.osd_message("Goruntu: Uzat", 2)
        return "stretch"
    end
    mp.osd_message("Bilinmeyen goruntu profili: " .. name, 3)
    return "original"
end

local function current_profile()
    if is_stretched then return "stretch" end
    if is_cropped then return "fill" end
    if (mp.get_property("video-crop", "") or "") ~= "" then return "auto-crop" end
    return "original"
end

mp.register_script_message("view_profile", function(name) apply_profile(name) end)
mp.register_script_message("view_profile_cycle", function()
    local cur = current_profile()
    local i = 1
    for k, v in ipairs(VIEW_PROFILES) do if v == cur then i = k end end
    apply_profile(VIEW_PROFILES[(i % #VIEW_PROFILES) + 1])
end)
mp.register_script_message("view_profile_status", function()
    mp.osd_message("Goruntu: " .. (VIEW_LABELS[current_profile()] or current_profile()), 3)
end)

-- test kancası
_G.crop_stretch__profile = function() return current_profile() end

-- Baglantilar (script bindings)
mp.add_key_binding(nil, "toggle_stretch", toggle_stretch)
mp.add_key_binding(nil, "toggle_crop", toggle_crop)
mp.add_key_binding(nil, "toggle_autocrop", toggle_autocrop)
mp.add_key_binding(nil, "reset_all", reset_all)

mp.register_script_message("toggle_stretch", toggle_stretch)
mp.register_script_message("toggle_crop", toggle_crop)
mp.register_script_message("toggle_autocrop", toggle_autocrop)
mp.register_script_message("reset_all", reset_all)
