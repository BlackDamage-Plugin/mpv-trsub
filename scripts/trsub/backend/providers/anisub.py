# -*- coding: utf-8 -*-
"""
AniSub (anisub.co) — Türkçe anime altyazı arşivi (Kitsugi-Beta AniSubSubtitleClient uyarlaması).
API anahtarı gerektirmez.

Akış:
  1. GET {base}/api/subtitles?q=<başlık>&per_page=50&page=1..2
  2. İndirme: GET {base}/api/subtitles/{id}/download → download_url (zip/rar/7z/ass/srt)
     (trsub.py paketi açar, doğru bölümü seçer ve tüm sezonu yerel önbelleğe alır.)
     Yedek: GET {base}/api/subtitle/{id}/archive → tek bölüm dosyası indirme.

Not: Site yeni adrese taşınırsa trsub.conf içinde `anisub_base_url=https://...` ayarlanabilir.
"""
import json
import re
import urllib.parse

from core import (ProviderError, SkipProvider, HttpError, title_matches, episode_in_name,
                  to_int, norm, SUB_EXTS, log)

NAME = "anisub"
LABEL = "AniSub"
DEFAULT_BASE = "https://anisub.co"


def _base(cfg):
    b = ((cfg or {}).get("anisub_base_url") or DEFAULT_BASE).strip().rstrip("/")
    return b or DEFAULT_BASE


def _is_tr(lang):
    low = (lang or "").strip().lower()
    return (not low) or low in ("tr", "tur", "turkish", "tr-tr", "türkçe", "turkce")


def _is_package(content_type, ep_desc=""):
    ct = (content_type or "").strip().lower()
    if ct in ("package", "pack", "batch", "full_season", "season", "paket"):
        return True
    ed = (ep_desc or "").strip().lower()
    if any(w in ed for w in ("paket", "pack", "batch", "tüm", "tamamı", "sezon")):
        return True
    if re.search(r"\b\d{1,3}\s*[-~]\s*\d{1,3}\b", ed):
        return True
    return False


def _get_json_checked(http, url, base):
    r = http.get(url, headers={"Accept": "application/json", "Referer": base + "/"})
    txt = r.text
    head = txt.lstrip()[:600].lower()
    if head.startswith("<!doctype") or head.startswith("<html"):
        if "taşınıyor" in txt.lower() or "openanime" in head:
            raise SkipProvider("AniSub bakımda (OpenAnime sunucularına taşınıyor)")
        raise ProviderError("AniSub: JSON yerine HTML döndü (bakım veya engel olabilir)")
    try:
        return json.loads(txt)
    except Exception:
        raise ProviderError("AniSub: beklenmeyen yanıt (JSON değil)")


def _extract_rows(data):
    if not isinstance(data, dict):
        return [], 1
    d = data.get("data")
    if isinstance(d, dict):
        rows = d.get("data") or []
        meta = d.get("meta") or {}
        last_page = to_int(meta.get("last_page") or d.get("last_page"), 1) or 1
        return rows if isinstance(rows, list) else [], last_page
    if isinstance(d, list):
        meta = data.get("meta") or {}
        return d, to_int(meta.get("last_page"), 1) or 1
    subs = data.get("subtitles")
    if isinstance(subs, list):
        return subs, 1
    return [], 1


def search(http, q, cfg):
    if not q.title:
        return []
    base = _base(cfg)
    raw_items = []
    seen_ids = set()
    page = 1
    last_page = 1
    while page <= 2 and page <= last_page:
        url = "%s/api/subtitles?%s" % (
            base, urllib.parse.urlencode({"q": q.title, "per_page": 50, "page": page}))
        data = _get_json_checked(http, url, base)
        rows, lp = _extract_rows(data)
        last_page = lp
        for obj in rows:
            if not isinstance(obj, dict):
                continue
            sid = obj.get("subtitle_id") or obj.get("id")
            if not sid or sid in seen_ids:
                continue
            seen_ids.add(sid)
            raw_items.append(obj)
        if len(raw_items) >= 25 or not rows:
            break
        page += 1

    items = []
    for obj in raw_items:
        sid = str(obj.get("subtitle_id") or obj.get("id"))
        lang = obj.get("subtitle_language") or obj.get("language") or ""
        if not _is_tr(lang):
            continue
        media = obj.get("media_info") or obj.get("mediaInfo") or {}
        romaji = (media.get("title_romaji") or "").strip()
        english = (media.get("title_english") or "").strip()
        rel = (obj.get("subtitle_release_name") or obj.get("description") or romaji or english or q.title).strip()
        ep_desc = (obj.get("episode_description") or "").strip()
        ct = (obj.get("content_type") or "").strip()
        pack = _is_package(ct, ep_desc)

        # Başlık uyumu (romaji, ingilizce veya sürüm adı)
        if not any(title_matches(q, t) for t in (romaji, english, rel) if t):
            continue

        se, ep = None, None
        if not pack:
            se, ep = episode_in_name(ep_desc)
            if ep is None:
                m_num = re.fullmatch(r"(?i)(?:b[oö]l[uü]m\s*)?0*(\d{1,3})", ep_desc)
                if m_num:
                    ep = int(m_num.group(1))
            if ep is None:
                se, ep = episode_in_name(rel)
            # Yanlış tek bölümü ele
            if q.episode is not None and ep is not None and ep != q.episode:
                continue
            if q.season is not None and se is not None and se != q.season:
                continue
        else:
            se_m = re.search(r"(?i)(?:season|sezon|s)\s*0*(\d{1,2})\b", ep_desc + " " + rel + " " + romaji)
            if se_m:
                se = int(se_m.group(1))

        dls = to_int(obj.get("downloads_count") or obj.get("download_count"), 0) or 0
        author = (obj.get("uploader_name") or obj.get("fansub") or obj.get("translator") or "").strip()
        note_parts = []
        if ep_desc:
            note_parts.append(ep_desc)
        if romaji and norm(romaji) != norm(q.title):
            note_parts.append(romaji)

        items.append({
            "provider": NAME,
            "id": sid,
            "release": rel,
            "releases": [x for x in (romaji, english) if x and x != rel],
            "title": romaji or english or q.title,
            "year": q.year,
            "author": author,
            "fps": None,
            "hi": False,
            "machine": bool(obj.get("is_ai_translated")),
            "pack": pack,
            "season": se,
            "episode": ep,
            "downloads": dls,
            "url": "%s/api/subtitles/%s/download" % (base, sid),
            "page": "%s/subtitles/%s" % (base, sid),
            "note": " · ".join(note_parts)[:40],
        })
    return items


def download(http, item, cfg):
    base = _base(cfg)
    sid = str(item.get("id") or "")
    if not sid:
        raise ProviderError("AniSub: altyazı kimliği yok")

    # 1) Resmî indirme bilgisi (/api/subtitles/{id}/download → download_url)
    dl_url = None
    fname = None
    try:
        info = _get_json_checked(http, "%s/api/subtitles/%s/download" % (base, sid), base)
        d = info.get("data") if isinstance(info, dict) else None
        if isinstance(d, dict) and d.get("download_url"):
            dl_url = d["download_url"]
            fname = d.get("filename")
    except SkipProvider:
        raise
    except Exception as e:
        log("anisub download info hatası:", e)

    if dl_url:
        r = http.get(dl_url, headers={"Accept": "*/*"}, referer=base + "/")
        if r.body and b"<html" not in r.body[:400].lower():
            return r.body, fname or r.filename or ("anisub_%s.zip" % sid)

    # 2) Yedek: sunucu arşiv listesi (/api/subtitle/{id}/archive)
    try:
        arch = _get_json_checked(http, "%s/api/subtitle/%s/archive" % (base, sid), base)
        files = arch.get("files") if isinstance(arch, dict) else None
        if isinstance(files, list) and files:
            want_ep = item.get("episode")
            picked = None
            for f in files:
                name = (f.get("name") or "")
                path = (f.get("path") or name)
                if not any(name.lower().endswith(ext) for ext in SUB_EXTS):
                    continue
                if want_ep is not None:
                    _, ep = episode_in_name(name)
                    if ep == want_ep:
                        picked = (name, path)
                        break
                elif picked is None:
                    picked = (name, path)
            if picked:
                u = "%s/api/subtitle/%s/archive/download?file=%s" % (
                    base, sid, urllib.parse.quote(picked[1], safe=""))
                r = http.get(u, headers={"Accept": "*/*"}, referer=base + "/")
                if r.body and b"<html" not in r.body[:400].lower():
                    return r.body, picked[0]
    except SkipProvider:
        raise
    except Exception as e:
        log("anisub archive hatası:", e)

    raise ProviderError("AniSub: indirme linki alınamadı")
