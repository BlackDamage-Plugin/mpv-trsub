# -*- coding: utf-8 -*-
"""AniSub (anisub.co) — Türkçe anime altyazıları ve sezon/toplu paketleri (resmî JSON API, anahtarsız)."""
import html
import json
import os
import re
import urllib.parse

from core import ProviderError, episode_in_name, norm, title_matches, to_float, to_int

NAME = "anisub"
LABEL = "AniSub"
BASE = "https://anisub.co"

_SEASON_SUFFIX_RE = re.compile(
    r"(?i)(?:\s*[:\-–—]?\s*(?:\d+(?:st|nd|rd|th)\s+season|season\s*\d+|\d+\.\s*sezon|s\d{1,2}|part\s*\d+|cour\s*\d+))+\s*$"
)
_SEASON_NUM_RE = re.compile(
    r"(?i)(?:(\d+)(?:st|nd|rd|th)\s+season|\bseason\s*(\d+)\b|\b(\d+)\.\s*sezon\b|\bs(\d{1,2})\b)"
)
_PART_RE = re.compile(r"(?i)\b(?:part|cour)\s*\d+\b")
_EP_RANGE_RE = re.compile(r"\b(\d{1,4})\s*[-–—~]\s*(\d{1,4})\b")
_CONTENT_EP_RE = re.compile(r"(?i)b[oö]l[uü]m\s*[:#\-]?\s*0*(\d{1,4})\b")
_DESC_EP_RE = re.compile(r"(?i)\b0*(\d{1,4})\s*\.\s*b[oö]l[uü]m")
_INERTIA_SCRIPT_RE = re.compile(r'<script\b[^>]*data-page[^>]*>(.*?)</script>', re.I | re.S)
_INERTIA_ATTR_RE = re.compile(r'data-page="([^"]+)"', re.I)


def _is_turkish(lang):
    low = norm(lang or "")
    return low in ("turkce", "turkish", "tr", "tur") or "turkce" in low or "turkish" in low


def _strip_season_suffix(title):
    return _SEASON_SUFFIX_RE.sub("", (title or "").strip()).strip()


def _media_matches(q, media):
    candidates = []
    for key in ("title_romaji", "title_english"):
        val = (media.get(key) or "").strip()
        if val:
            candidates.append(val)
            stripped = _strip_season_suffix(val)
            if stripped and stripped != val:
                candidates.append(stripped)
    for cand in candidates:
        if title_matches(q, cand):
            return True
    return False


def _infer_season(media, release_name):
    se, _ = episode_in_name(release_name or "")
    if se is not None:
        return se
    titles = " ".join(filter(None, [media.get("title_romaji"), media.get("title_english")]))
    m = _SEASON_NUM_RE.search(titles)
    if m:
        for grp in m.groups():
            if grp:
                return to_int(grp)
    if _PART_RE.search(titles):
        # Part 2 / Cour 2 paketleri çoğu zaman mutlak bölüm numarası (12-23) taşır; sezon eşleşmesini kısıtlama.
        return None
    fmt = str(media.get("format") or "").upper()
    if fmt == "MOVIE":
        return None
    if fmt in ("TV", "TV_SHORT", "ONA", "OVA"):
        return 1
    return None


def _parse_episode_info(row, extra_ep_map):
    """Dönüş: (is_pack, season_override, episode, range_label)."""
    sid = to_int(row.get("subtitle_id"))
    ctype = str(row.get("content_type") or "").strip()
    ctype_low = norm(ctype)
    ep_desc = str(row.get("episode_description") or "").strip()
    release_name = str(row.get("subtitle_release_name") or "").strip()
    desc = str(row.get("description") or "").strip()
    file_count = to_int(row.get("file_count")) or 0
    media = row.get("media_info") or {}
    media_fmt = str(media.get("format") or "").upper()

    rel_se, rel_ep = episode_in_name(release_name)

    # Film
    if ("film" in ctype_low or media_fmt == "MOVIE") and "paket" not in ctype_low and file_count <= 1:
        return False, None, None, ""

    # Aralık içeren episode_description (örn. "1-26", "1-12") → kesin paket
    rm = _EP_RANGE_RE.search(ep_desc)
    if rm:
        return True, rel_se, None, "%s-%s" % (rm.group(1), rm.group(2))

    # Paket / çoklu dosya
    if "paket" in ctype_low or "batch" in ctype_low or file_count > 1:
        # Bazı yükleyiciler tek bölümü yanlışlıkla "Paket" olarak işaretleyebiliyor.
        if file_count <= 1:
            single_m = re.fullmatch(r"(?i)(?:b[oö]l[uü]m\s*)?0*(\d{1,4})", ep_desc)
            if single_m:
                ep = to_int(single_m.group(1))
                if ep is not None and (rel_ep is None or rel_ep == ep):
                    return False, rel_se, ep, ""
        range_label = ep_desc
        if not range_label and desc:
            dm = _EP_RANGE_RE.search(desc)
            if dm:
                range_label = "%s-%s" % (dm.group(1), dm.group(2))
        if not range_label and file_count > 1:
            range_label = "%d dosya" % file_count
        return True, rel_se, None, range_label

    # Tek bölüm numarası çıkarımı
    ep = None
    cm = _CONTENT_EP_RE.search(ctype)
    if cm:
        ep = to_int(cm.group(1))
    if ep is None and sid is not None and sid in extra_ep_map:
        ep = extra_ep_map[sid]
    if ep is None and ep_desc:
        dm = re.search(r"(?i)(?:b[oö]l[uü]m\s*[:#\-]?\s*|^)0*(\d{1,4})\b", ep_desc)
        if dm:
            ep = to_int(dm.group(1))
    if ep is None and rel_ep is not None:
        ep = rel_ep
    if ep is None and desc:
        dm = _DESC_EP_RE.search(desc)
        if dm:
            ep = to_int(dm.group(1))
    return False, rel_se, ep, ""


def _fetch_anime_ep_map(http, slug):
    """Eski API kayıtlarında eksik olan episode_number alanını anime sayfasından (Inertia) tamamla."""
    out = {}
    if not slug:
        return out
    url = BASE + "/anime/" + urllib.parse.quote(str(slug).strip("/"), safe="/-")
    try:
        page_html = http.get_text(url, headers={"Accept": "text/html,application/xhtml+xml"}, timeout=10)
    except Exception:
        return out
    payload = None
    m = _INERTIA_SCRIPT_RE.search(page_html or "")
    if m:
        try:
            payload = json.loads(m.group(1))
        except Exception:
            payload = None
    if payload is None:
        m = _INERTIA_ATTR_RE.search(page_html or "")
        if m:
            try:
                payload = json.loads(html.unescape(m.group(1)))
            except Exception:
                payload = None
    if not isinstance(payload, dict):
        return out
    subs = (payload.get("props") or {}).get("subtitles") or []
    if isinstance(subs, dict):
        subs = subs.get("data") or []
    for s in subs:
        if not isinstance(s, dict):
            continue
        sid = to_int(s.get("subtitle_id"))
        ep = to_int(s.get("episode_number"))
        if sid is not None and ep is not None and ep > 0:
            out[sid] = ep
    return out


def _fetch_api_subtitles(http, query_text, max_pages=2):
    rows = []
    seen_ids = set()
    for page in range(1, max_pages + 1):
        params = urllib.parse.urlencode({"q": query_text, "per_page": 50, "page": page})
        url = BASE + "/api/subtitles?" + params
        data = http.get_json(url, headers={"Accept": "application/json"})
        if not isinstance(data, dict) or not data.get("success", True):
            break
        block = data.get("data") or {}
        if isinstance(block, dict):
            items = block.get("data") or []
            meta = block.get("meta") or {}
        elif isinstance(block, list):
            items = block
            meta = {}
        else:
            break
        for row in items:
            if not isinstance(row, dict):
                continue
            sid = row.get("subtitle_id")
            if sid in seen_ids:
                continue
            seen_ids.add(sid)
            rows.append(row)
        last_page = to_int(meta.get("last_page")) or 1
        if page >= last_page or not items:
            break
        tr_count = sum(1 for r in rows if _is_turkish(r.get("subtitle_language")))
        if tr_count >= 25:
            break
    return rows


def _format_release(title, raw_release, is_pack, season, episode, range_label, sub_type, fmt):
    # Eğer release adı zaten tam sahne/fansub dosya adına benziyorsa koru
    if raw_release and (len(raw_release) >= 24 or re.search(r"S\d{1,2}E\d{1,3}|1080p|720p|WEB-DL|BluRay", raw_release, re.I)):
        base = raw_release
    else:
        parts = [title]
        if is_pack:
            parts.append("[Paket%s]" % ((" " + range_label) if range_label else ""))
        elif episode is not None:
            if season is not None:
                parts.append("S%02dE%02d" % (season, episode))
            else:
                parts.append("E%02d" % episode)
        base = " ".join(p for p in parts if p)
        if raw_release and norm(raw_release) not in norm(base):
            base = "%s — %s" % (base, raw_release)

    tags = []
    if is_pack and "paket" not in norm(base):
        tags.append("Paket" + ((" " + range_label) if range_label else ""))
    if sub_type and norm(sub_type) not in norm(base):
        tags.append(sub_type)
    if fmt:
        tags.append(fmt.upper())
    if tags:
        return "%s [%s]" % (base, " · ".join(tags))
    return base


def search(http, q, cfg):
    del cfg
    if not q.title:
        return []

    rows = _fetch_api_subtitles(http, q.title, max_pages=2)
    matched_rows = []
    for row in rows:
        vis = str(row.get("visibility") or "public").lower()
        if vis not in ("public", ""):
            continue
        if not _is_turkish(row.get("subtitle_language")):
            continue
        media = row.get("media_info") or {}
        if media and not _media_matches(q, media):
            continue
        matched_rows.append(row)

    # Eski kayıtlarda episode_number listelemede yoksa, ilgili anime sayfasından tek istekle tamamla
    need_slugs = []
    for row in matched_rows:
        ctype_low = norm(row.get("content_type") or "")
        if "paket" in ctype_low or "film" in ctype_low or (to_int(row.get("file_count")) or 0) > 1:
            continue
        is_pack, _, ep, _ = _parse_episode_info(row, {})
        if not is_pack and ep is None:
            slug = (row.get("media_info") or {}).get("url_slug") or ""
            if slug and slug not in need_slugs:
                need_slugs.append(slug)

    extra_ep_map = {}
    for slug in need_slugs[:3]:
        extra_ep_map.update(_fetch_anime_ep_map(http, slug))

    is_movie_query = (q.episode is None and not q.is_series)
    out = []
    seen = set()

    for row in matched_rows:
        sid = row.get("subtitle_id")
        if sid is None or sid in seen:
            continue
        media = row.get("media_info") or {}
        title = (media.get("title_romaji") or media.get("title_english") or q.title).strip()
        raw_release = (row.get("subtitle_release_name") or "").strip()
        sub_type = (row.get("subtitle_type") or "").strip()
        fmt = (row.get("format") or "").strip().lower()
        file_count = to_int(row.get("file_count")) or 0
        is_pack, se_override, episode, range_label = _parse_episode_info(row, extra_ep_map)
        season = se_override if se_override is not None else _infer_season(media, raw_release)

        # Bölüm sorgusunda kesinlikle farklı tek bölümleri ele (paketleri koru)
        if q.episode is not None and not is_pack and episode is not None and episode != q.episode:
            continue
        # Film sorgusunda dizi paketlerini / bölümlerini ele
        if is_movie_query and (is_pack or episode is not None):
            continue

        seen.add(sid)
        release = _format_release(title, raw_release, is_pack, season, episode, range_label, sub_type, fmt)
        releases = [release]
        if raw_release and raw_release not in releases:
            releases.append(raw_release)

        uploader = row.get("uploader") or {}
        author = (row.get("subtitle_translator") or uploader.get("display_name") or uploader.get("user_name") or "").strip()
        fps_val = to_float(row.get("fps"))
        dl_url = (row.get("download_endpoint") or "").strip() or ("%s/api/subtitles/%s/download" % (BASE, sid))
        page_url = (row.get("url") or "").strip() or ("%s/altyazi/%s" % (BASE, sid))

        note_parts = []
        if is_pack:
            note_parts.append("Paket" + ((" (%s)" % range_label) if range_label else ""))
        elif episode is not None:
            note_parts.append("Bölüm %d" % episode)
        elif str(media.get("format") or "").upper() == "MOVIE":
            note_parts.append("Film")
        if fmt:
            note_parts.append(fmt.upper())
        if fps_val:
            note_parts.append("%s fps" % str(row.get("fps")))
        if file_count > 1 and ("dosya" not in (range_label or "")):
            note_parts.append("%d dosya" % file_count)

        out.append({
            "provider": NAME,
            "id": str(sid),
            "release": release,
            "releases": releases,
            "title": title,
            "year": to_int(media.get("season_year")),
            "author": author,
            "fps": str(row.get("fps")) if fps_val else None,
            "hi": False,
            "machine": bool(row.get("is_ai_translated")),
            "pack": bool(is_pack),
            "season": season,
            "episode": episode,
            "downloads": to_int(row.get("downloads_count")) or 0,
            "url": dl_url,
            "page": page_url,
            "note": " · ".join(note_parts),
            "_format": fmt,
        })

    return out


def _looks_like_html(body):
    head = (body or b"")[:256].lstrip().lower()
    return head.startswith((b"<!doctype html", b"<html"))


def download(http, item, cfg):
    del cfg
    url = (item.get("url") or "").strip()
    sid = str(item.get("id") or "subtitle")
    if not url:
        url = "%s/api/subtitles/%s/download" % (BASE, sid)
    page = (item.get("page") or "").strip() or ("%s/altyazi/%s" % (BASE, sid))
    fallback_ext = (item.get("_format") or "srt").lstrip(".") or "srt"

    resp = http.get(url, headers={"Accept": "*/*", "Referer": page})
    ct = (resp.headers.get("Content-Type") or "").lower() if resp.headers else ""
    body = resp.body or b""
    if not body:
        raise ProviderError("AniSub boş yanıt döndürdü")

    # Yeni yüklemeler JSON ile CDN indirme bağlantısı döndürür; eski yüklemeler doğrudan arşiv/dosya döndürür.
    if "json" in ct or body.lstrip().startswith(b"{"):
        try:
            payload = json.loads(body.decode("utf-8", "replace"))
        except Exception:
            raise ProviderError("AniSub indirme yanıtı okunamadı")
        if isinstance(payload, dict) and payload.get("success") is False:
            msg = payload.get("message") or payload.get("error") or "indirme reddedildi"
            raise ProviderError("AniSub: %s" % msg)
        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, dict):
            data = payload if isinstance(payload, dict) else {}
        cdn_url = (data.get("download_url") or data.get("url") or "").strip()
        if not cdn_url:
            raise ProviderError("AniSub indirme bağlantısı bulunamadı")
        fname = (data.get("filename") or "").strip()
        r2 = http.get(cdn_url, headers={"Accept": "*/*", "Referer": page})
        if not r2.body:
            raise ProviderError("AniSub CDN dosyası boş döndü")
        if _looks_like_html(r2.body):
            raise ProviderError("AniSub dosya yerine HTML sayfa döndürdü")
        return r2.body, fname or r2.filename or ("anisub-%s.%s" % (sid, fallback_ext))

    if _looks_like_html(body):
        raise ProviderError("AniSub dosya yerine HTML sayfa döndürdü (giriş/engel olabilir)")

    fname = resp.filename
    if not fname or fname == "download":
        fname = "anisub-%s.%s" % (sid, fallback_ext)
    return body, fname
