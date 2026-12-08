# -*- coding: utf-8 -*-
"""
AltyaziDB resmî REST API (altyazidb.com/api/v1) — kişisel API anahtarıyla.

Neden ikinci bir AltyaziDB adapter'ı?
  * `altyazidb.py` anahtarsız Stremio ucunu (altyazidb.online) kullanır; arama dili
    ve paket mantığı sınırlıdır.
  * Resmî API çok daha zengin: `fps`, `duration` (video süresi → senkron kontrolü),
    `ai_ceviri` / `hearing_impaired` / `forced` / `foreign_parts` bayrakları,
    `episode=PAKET` sezon paketi filtresi ve `extract_ep` ile bölüm ayıklama,
    `archive_url` (ZIP/RAR) ve `download_url` (hazır altyazı) ayrımı.
  * İkisi birbirini yedekler: anahtar yoksa bu adapter `SkipProvider` ile susar,
    anahtarsız adapter çalışmaya devam eder.

Anahtar: altyazidb.com → giriş yap → Profil → "Geliştirici API" sekmesi → yeni anahtar.
  (Eski "altyazidb.com/profil" adresi 404 veriyor; site DLE tabanlı, profil /user/<ad>/.)
  `trsub.conf: altyazidb_api_key=`
"""
import urllib.parse

from core import (ProviderError, SkipProvider, resolve_imdb_id, episode_in_name,
                  to_float, to_int)

NAME = "altyazidb_api"
LABEL = "AltyaziDB (API)"
API = "https://altyazidb.com/api/v1"
WEB = "https://altyazidb.com"
PAGE = 20


def _key(cfg):
    return (cfg.get("altyazidb_api_key") or "").strip()


def _headers(cfg):
    return {"Accept": "application/json", "X-API-Key": _key(cfg)}


def _get(http, path, cfg, **params):
    qs = {k: v for k, v in params.items() if v not in (None, "", False)}
    url = "%s/%s?%s" % (API, path.strip("/"), urllib.parse.urlencode(qs))
    try:
        return http.get_json(url, headers=_headers(cfg)) or {}
    except Exception as e:
        msg = str(e)
        if "401" in msg or "403" in msg:
            raise ProviderError("AltyaziDB API: anahtar reddedildi (401/403) — "
                                "altyazidb.com profilinden yeni anahtar al")
        if "429" in msg:
            raise ProviderError("AltyaziDB API: istek sınırı (429) — biraz bekle")
        raise


def _items_from_rows(rows, q, movie, is_series=False):
    items = []
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        lang = (row.get("language") or "").lower()
        if lang not in ("tr", "tur", "turkish"):
            continue
        ep_raw = row.get("episode")
        pack = str(ep_raw).strip().upper() == "PAKET" or to_int(row.get("is_package")) == 1
        ep = to_int(ep_raw) if not pack else None
        if q.episode is not None and ep is not None and ep != q.episode and not pack:
            continue
        releases = [r for r in (row.get("releases") or []) if isinstance(r, str)]
        if not releases:
            releases = [v.get("file") for v in (row.get("versions") or []) if isinstance(v, dict)]
        releases = [r for r in releases if r]
        if not is_series and (pack or (to_int(row.get("season")) and ep is not None)):
            continue   # film aramasında dizi satırı gelmez; gelirse at
        if q.episode is not None and ep is None and not pack:
            # bölüm bilgisi yok: release adında SxxEyy var mı? Varsa doğru bölüm olmalı,
            # yoksa bu satır başka bir içeriğe ait (ör. film) → ele
            se = [(s_, e_) for s_, e_ in (episode_in_name(r) for r in releases) if e_ is not None]
            if not se:
                continue
            if not any(e_ == q.episode and (s_ is None or q.season is None or s_ == q.season)
                       for s_, e_ in se):
                continue
        title = (movie or {}).get("title") or q.title
        items.append({
            "provider": NAME,
            "id": str(row.get("id") or ""),
            "release": releases[0] if releases else (row.get("translator") or ""),
            "releases": [r for r in releases if r],
            "title": title,
            "year": to_int((movie or {}).get("year")) or q.year,
            "author": (row.get("translator") or row.get("uploader") or "").strip(),
            "fps": to_float(row.get("fps")),
            "duration": (row.get("duration") or row.get("sure_bilgisi") or "").strip(),
            "hi": to_int(row.get("hearing_impaired")) == 1,
            "machine": to_int(row.get("ai_ceviri")) == 1,
            "forced": to_int(row.get("forced")) == 1,
            "foreign": to_int(row.get("foreign_parts")) == 1,
            "pack": pack,
            "season": to_int(row.get("season")),
            "episode": ep,
            "downloads": to_int(row.get("downloads"), 0),
            # indirme: archive_url (zip/rar) veya download_url (hazır dosya)
            "url": (row.get("archive_url") or row.get("download_url") or ""),
            "page": "%s/index.php?do=subtitle&id=%s" % (WEB, row.get("id")),
            "note": (row.get("translator_note") or "").strip(),
        })
    return items


def search(http, q, cfg):
    if not _key(cfg):
        raise SkipProvider("AltyaziDB API anahtarı yok — altyazidb.com giriş → Profil → "
                           "Geliştirici API sekmesi (trsub.conf: altyazidb_api_key=)")
    if not q.title:
        return []

    is_series = bool(q.is_series or q.episode is not None)
    imdb_id = resolve_imdb_id(http, q, cfg)

    def call(**overrides):
        params = {
            "lang": "tr",
            "page": 1,
            "season": q.season if is_series else None,
            "episode": q.episode if is_series else None,
            "content_type": "series" if is_series else "movie",
        }
        params.update(overrides)
        data = _get(http, "search", cfg, **params)
        return data

    data = {}
    if imdb_id:
        data = call(imdb_id=imdb_id)
    if not (data.get("data") or []):
        data = call(title=q.title, year=q.year, imdb_id=None)
    if not (data.get("data") or []) and is_series:
        # sezon/bölüm tutmadıysa daraltmayı bırak
        data = call(title=q.title, year=q.year, imdb_id=None, season=None, episode=None)

    rows = data.get("data") or []
    movie = data.get("movie") or {}
    items = _items_from_rows(rows, q, movie, is_series)

    if q.episode is not None and not any(i.get("episode") == q.episode for i in items):
        # sadece paket/hazır aralık geldiyse paketleri de göster (core bölümü seçer)
        pass
    return items


def download(http, item, cfg):
    url = (item.get("url") or "").strip()
    if not url:
        raise ProviderError("AltyaziDB API: indirme bağlantısı yok — tarayıcıda aç")
    if url.startswith("/"):
        url = WEB + url
    r = http.get(url, headers=_headers(cfg), referer=item.get("page") or WEB + "/")
    body = r.body or b""
    if not body:
        raise ProviderError("AltyaziDB API: boş yanıt")
    if body[:400].lstrip().lower().startswith(b"<html"):
        raise ProviderError("AltyaziDB API: altyazı yerine HTML döndü — tarayıcıda aç")
    return body, r.filename or ("altyazidb_%s.zip" % (item.get("id") or "sub"))
