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

-- 2b. TEK TUSLA GORUNTU PROFILI: orijinal / sigdir / doldur / uzat
-- trsub menüsündeki "Görüntü profili" satırları buraya yönlendirilir.
local PROFILE_LABELS = {
    ["orijinal"] = "Orijinal goruntu (kirpma/uzatma yok)",
    ["sigdir"] = "Sigdir: tam goruntu (siyah bar olabilir)",
    ["doldur"] = "Doldur: oran korunur, kenarlar kirpilir",
    ["uzat"] = "Uzat: esneterek ekrani doldur",
}

function set_profile(name)
    name = tostring(name or ""):lower()
    -- locale'e takilmamak icin hem "sigdir" hem "sığdır" kabul edilir
    if name == "sığdır" then name = "sigdir" end
    if name == "kirpilmis" or name == "kırpılmış" then name = "orijinal" end
    if name == "orijinal" then
        reset_all()
    elseif name == "sigdir" then
        mp.set_property("video-crop", "")
        mp.set_property_number("video-scale-y", 1.0)
        mp.set_property_number("video-scale-x", 1.0)
        mp.set_property_number("video-zoom", 0.0)
        mp.set_property_number("panscan", 0.0)
        mp.set_property("video-aspect-override", "-1")
        mp.set_property("keepaspect", "yes")
        is_stretched = false
        is_cropped = false
        mp.osd_message(PROFILE_LABELS.sigdir, 2)
    elseif name == "doldur" then
        if not is_cropped then toggle_crop() end
        if is_stretched then
            mp.set_property_number("video-scale-y", 1.0)
            mp.set_property("video-aspect-override", "-1")
            mp.set_property("keepaspect", "yes")
            is_stretched = false
        end
    elseif name == "uzat" then
        if not is_stretched then toggle_stretch() end
        if is_cropped then
            mp.set_property_number("video-zoom", 0.0)
            mp.set_property_number("panscan", 0.0)
            is_cropped = false
        end
    else
        mp.osd_message("Bilinmeyen goruntu profili: " .. name, 2)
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

-- Baglantilar (script bindings)
mp.add_key_binding(nil, "toggle_stretch", toggle_stretch)
mp.add_key_binding(nil, "toggle_crop", toggle_crop)
mp.add_key_binding(nil, "toggle_autocrop", toggle_autocrop)
mp.add_key_binding(nil, "reset_all", reset_all)

mp.register_script_message("toggle_stretch", toggle_stretch)
mp.register_script_message("toggle_crop", toggle_crop)
mp.register_script_message("toggle_autocrop", toggle_autocrop)
mp.register_script_message("reset_all", reset_all)
mp.register_script_message("set_profile", set_profile)
