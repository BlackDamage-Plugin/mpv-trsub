# -*- coding: utf-8 -*-
"""SubSource — Turkish-capable subtitle API (personal API key required).

API: https://api.subsource.net/api/v1
Authentication: X-API-Key. Search returns subtitle ZIP downloads.
"""
import urllib.parse

from core import HttpError, ProviderError, SkipProvider, episode_in_name, to_int

NAME = "subsource"
LABEL = "SubSource (deneysel)"
API = "https://api.subsource.net/api/v1"
SITE = "https://subsource.net"
API_DOCS = SITE + "/api-docs"


def _get_json(http, path, params, key):
    url = API + path + "?" + urllib.parse.urlencode(params)
    try:
        data = http.get_json(url, headers={"Accept": "application/json", "X-API-Key": key})
    except HttpError as e:
        if e.code in (401, 403):
            raise ProviderError("SubSource: API anahtarı reddedildi (HTTP %d) — hesabındaki anahtarı kontrol et" % e.code)
        if e.code == 429:
            raise ProviderError("SubSource: istek sınırı aşıldı (429); biraz sonra yeniden dene")
        raise
    if not isinstance(data, dict) or data.get("success") is False:
        message = data.get("message") if isinstance(data, dict) else None
        raise ProviderError("SubSource: geçersiz API yanıtı%s" % (": " + str(message)[:100] if message else ""))
    rows = data.get("data")
    if not isinstance(rows, list):
        raise ProviderError("SubSource: API yanıtında sonuç listesi yok")
    return rows


def _movie_matches(row, q):
    movie_id = row.get("movieId")
    if movie_id is None:
        return False
    kind = str(row.get("type") or "").lower()
    expected = "series" if q.is_series or q.episode is not None else "movie"
    if kind and kind not in (expected, "tvseries" if expected == "series" else expected):
        return False
    if q.imdb_id and row.get("imdbId") and str(row["imdbId"]).lower() != q.imdb_id.lower():
        return False
    year = to_int(row.get("releaseYear"))
    if q.year and year and abs(year - q.year) > 1:
        return False
    season = to_int(row.get("season"))
    if q.season is not None and season is not None and season != q.season:
        return False
    return True


def _find_title(http, q, key):
    base = {"type": "series" if q.is_series or q.episode is not None else "movie"}
    if q.season is not None:
        base["season"] = q.season
    candidates = []
    if q.imdb_id:
        candidates = _get_json(http, "/movies/search", dict(base, searchType="imdb", imdb=q.imdb_id), key)
    if not candidates:
        params = dict(base, searchType="text", q=q.title)
        if q.year is not None:
            params["year"] = q.year
        candidates = _get_json(http, "/movies/search", params, key)
    return next((row for row in candidates if _movie_matches(row, q)), None)


def search(http, q, cfg):
    key = str((cfg or {}).get("subsource_api_key") or "").strip()
    if not key:
        raise SkipProvider("kişisel API anahtarı gerekli — subsource.net hesabı / API docs: " + API_DOCS)
    if not q.title:
        return []
    movie = _find_title(http, q, key)
    if not movie:
        return []

    params = {"movieId": movie["movieId"], "language": "turkish", "limit": 100, "page": 1}
    subtitles = _get_json(http, "/subtitles", params, key)
    items = []
    seen = set()
    for sub in subtitles:
        if not isinstance(sub, dict):
            continue
        if str(sub.get("language") or "").strip().lower() not in ("turkish", "turkce", "tr", "tur"):
            continue
        subtitle_id = str(sub.get("subtitleId") or "").strip()
        if not subtitle_id or subtitle_id in seen:
            continue
        seen.add(subtitle_id)
        releases = sub.get("releaseInfo") or []
        if isinstance(releases, str):
            releases = [releases]
        releases = [str(release).strip() for release in releases if str(release).strip()]
        release = " / ".join(releases) or str(sub.get("title") or movie.get("title") or q.title)
        season, episode = episode_in_name(release)
        if q.episode is not None:
            if episode is not None and episode != q.episode:
                continue
            if season is not None and q.season is not None and season != q.season:
                continue
            if episode is None:
                episode = q.episode
            if season is None:
                season = q.season
        lower_release = release.lower()
        pack = bool(to_int(sub.get("files"), 0) > 1 or any(
            marker in lower_release for marker in ("season pack", "full season", "sezon paketi", "tüm sezon")
        ))
        url = API + "/subtitles/" + urllib.parse.quote(subtitle_id, safe="") + "/download"
        page = str(sub.get("link") or sub.get("url") or SITE)
        if page.startswith("/"):
            page = SITE + page
        items.append({
            "provider": NAME,
            "id": subtitle_id,
            "release": release,
            "releases": releases,
            "title": movie.get("title") or q.title,
            "year": to_int(movie.get("releaseYear")) or q.year,
            "author": str(sub.get("uploader") or sub.get("uploaderName") or ""),
            "fps": None,
            "hi": bool(sub.get("hearingImpaired")),
            "machine": str(sub.get("productionType") or "").lower() == "machine",
            "pack": pack,
            "season": season,
            "episode": episode,
            "downloads": to_int(sub.get("downloads"), 0),
            "url": url,
            "page": page,
            "note": "",
        })
    return items


def download(http, item, cfg):
    key = str((cfg or {}).get("subsource_api_key") or "").strip()
    if not key:
        raise ProviderError("SubSource indirme için kişisel API anahtarı gerekli")
    subtitle_id = str(item.get("id") or "").strip()
    if not subtitle_id.isdigit():
        raise ProviderError("SubSource altyazı kimliği geçersiz")
    url = API + "/subtitles/" + urllib.parse.quote(subtitle_id, safe="") + "/download"
    try:
        response = http.get(url, headers={"Accept": "application/zip, application/octet-stream", "X-API-Key": key})
    except HttpError as e:
        if e.code in (401, 403):
            raise ProviderError("SubSource: API anahtarı indirme için reddedildi (HTTP %d)" % e.code)
        if e.code == 429:
            raise ProviderError("SubSource: istek sınırı aşıldı (429); biraz sonra yeniden dene")
        raise
    if response.status != 200 or not response.body:
        raise ProviderError("SubSource altyazı indirmesi boş/hatalı yanıt verdi")
    return response.body, response.filename or ("subsource-%s.zip" % subtitle_id)
