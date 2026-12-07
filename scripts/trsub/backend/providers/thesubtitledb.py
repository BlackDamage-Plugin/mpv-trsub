# -*- coding: utf-8 -*-
"""The Subtitle DB (TSDB) — resmi, anahtarsız altyazı arama API'si.

IMDb kimliğiyle film/dizi bölümü arar; başlık tabanlı fallback kullanır.
Anime için IMDb eşlemesi bulunan başlıklar da çalışır. Kaynak SRT/ASS/SSA/VTT
sunabilir. TSDB lookup endpoint'leri anahtarsızdır; API'nin talep ettiği atıf
README ve kaynak araştırması belgelerinde yer alır.
"""
import re
import urllib.parse

from core import (HttpError, ProviderError, resolve_imdb_id, episode_in_name,
                  to_float, to_int)

NAME = "thesubtitledb"
LABEL = "The Subtitle DB (TSDB)"
API = "https://api.thesubtitledb.org"
WEB = "https://thesubtitledb.org"
_ALLOWED_FORMATS = {"srt", "ass", "ssa", "vtt"}


def _lookup_url(q, imdb_id):
    if imdb_id:
        path = "/v1/by-imdb/" + urllib.parse.quote(imdb_id, safe="")
        if q.episode is not None or q.is_series:
            season = int(q.season if q.season is not None else 1)
            if q.episode is not None:
                path += "/season/%d/episode/%d" % (season, int(q.episode))
            else:
                path += "/season/%d" % season
        return API + path

    query = q.title or ""
    if q.episode is not None:
        season = int(q.season if q.season is not None else 1)
        query += " S%02dE%02d" % (season, int(q.episode))
    params = {"q": query, "type": "tv" if (q.is_series or q.episode is not None) else "movie"}
    return API + "/v1/by-title?" + urllib.parse.urlencode(params)


def _items(data, q):
    if not isinstance(data, dict):
        return []
    subtitles = data.get("subtitles") or {}
    rows = subtitles.get("items") or [] if isinstance(subtitles, dict) else []
    title_data = data.get("title") or {}
    media_title = title_data.get("name") or q.title
    media_year = to_int(title_data.get("year")) or q.year
    found = []
    seen = set()
    for sub in rows:
        if not isinstance(sub, dict):
            continue
        lang = str(sub.get("language") or "").strip().lower()
        if lang not in ("tr", "tur", "turkish", "tr-tr"):
            continue
        fmt = str(sub.get("format") or "srt").strip().lower().lstrip(".")
        if fmt not in _ALLOWED_FORMATS:
            continue
        sub_id = str(sub.get("id") or "").strip()
        raw_url = str(sub.get("download_url") or "").strip()
        if not sub_id.isdigit():
            continue
        # API contracts use its own HTTPS /get/{id} route. Do not accept an
        # arbitrary host from metadata; download redirects are followed by Http.
        expected_url = API + "/get/" + sub_id
        if raw_url and raw_url != expected_url:
            parsed = urllib.parse.urlsplit(raw_url)
            if parsed.scheme != "https" or parsed.netloc.lower() != "api.thesubtitledb.org":
                continue
        if sub_id in seen:
            continue
        seen.add(sub_id)

        release = str(sub.get("release_name") or media_title or "TSDB").strip()
        season, episode = episode_in_name(release)
        season = to_int(sub.get("season"), season)
        episode = to_int(sub.get("episode"), episode)
        if q.episode is not None:
            if episode is not None and episode != q.episode:
                continue
            if season is not None and q.season is not None and season != q.season:
                continue
            # The exact episode endpoint has already filtered server-side.
            if episode is None:
                episode = q.episode
            if season is None:
                season = q.season if q.season is not None else 1

        ai = sub.get("ai")
        machine = bool(ai) or bool(sub.get("ai_transcribed"))
        # Human-made is the default integration policy; do not trust only the
        # server-side filter, since API mirrors and fixtures may return AI rows.
        if machine:
            continue
        fps = to_float(sub.get("fps"))
        cues = to_int(sub.get("cues"), 0)
        notes = []
        if cues:
            notes.append("%d satır" % cues)
        if ai:
            notes.append("AI: " + str(ai))
        elif sub.get("ai_transcribed"):
            notes.append("AI üretimi")
        date = str(sub.get("added_at") or "")[:10]
        if date:
            notes.append(date)

        found.append({
            "provider": NAME,
            "id": sub_id,
            "release": release,
            "releases": [],
            "filename": "TSDB-%s.%s" % (sub_id, fmt),
            "title": media_title,
            "year": media_year,
            "author": str(sub.get("uploader") or ""),
            "fps": fps,
            "hi": bool(sub.get("hearing_impaired")),
            "machine": machine,
            "pack": False,
            "season": season,
            "episode": episode,
            "downloads": to_int(sub.get("download_count"), 0),
            "url": expected_url,
            "page": WEB,
            "note": " · ".join(notes),
        })
    return found


def search(http, q, cfg):
    if not (q.title or q.imdb_id):
        return []
    imdb_id = q.imdb_id
    if not imdb_id:
        try:
            imdb_id = resolve_imdb_id(http, q, cfg)
        except Exception:
            imdb_id = ""
    url = _lookup_url(q, imdb_id)
    params = {"lang": "tr", "limit": 50, "ai": "exclude"}
    url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    try:
        data = http.get_json(url, headers={"Accept": "application/json"})
    except HttpError as e:
        # A title may not be indexed. Treat that as an empty provider result,
        # while keeping throttling/outage/auth errors visible in source status.
        if e.code == 404:
            return []
        raise
    except Exception as e:
        raise ProviderError("TSDB araması başarısız: %s" % e)
    return _items(data, q)


def download(http, item, cfg):
    sub_id = str(item.get("id") or "").strip()
    if not sub_id.isdigit():
        raise ProviderError("TSDB: geçersiz altyazı kimliği")
    url = API + "/get/" + sub_id
    response = http.get(url, headers={"Accept": "*/*"})
    body = response.body or b""
    if not body or b"<html" in body[:512].lower() or b"<!doctype html" in body[:512].lower():
        raise ProviderError("TSDB: altyazı yerine hata sayfası döndü")
    filename = response.filename or item.get("filename") or "TSDB-%s.srt" % sub_id
    if not re.search(r"\.(srt|ass|ssa|vtt)$", filename, re.I):
        filename = item.get("filename") or "TSDB-%s.srt" % sub_id
    return body, filename
