# -*- coding: utf-8 -*-
"""
Anizium (api.anizium.co) — Yalnızca altyazı sağlayıcısı (video akışı/indirme yapmaz).
Eşleşen anime bölümünün Türkçe (.ass/.srt/.vtt) altyazı dosyasını indirir;
WebVTT gelirse otomatik olarak temiz SRT formatına dönüştürür.

Oturum: Cloudstream eklentisinin paketlenmiş user-session başlığı varsayılan kullanılır;
401 durumunda kullanıcı kendi değerini trsub.conf: anizium_session= alanından verebilir.
"""
from datetime import datetime, timedelta, timezone
import os
import random
import re
import time
import urllib.parse

from core import HttpError, ProviderError, title_matches

NAME = "anizium"
LABEL = "Anizium"
API_BASE = "https://api.anizium.co"
WEB_BASE = "https://x.anizium.co"
# Public fallback user-session header bundled by the upstream Cloudstream plugin.
# It lets the adapter work without asking users to extract a browser session;
# users can override it in trsub.conf if Anizium rotates/rejects this value.
DEFAULT_SESSION = "01570d01545f55510102040f525d390e00094f0556514e2d1d5201580100071e030350115a53534c05550f535143455c085c54101215"
DEFAULT_PROFILE = "null"
_TOKEN_KEY = "hlxjl1c2w281ax473rt1ofgrvhyjvi"
_SUB_EXT_RE = re.compile(r"\.(ass|ssa|srt|vtt)(?:\?|$)", re.I)


class AniziumSessionError(ProviderError):
    """Anizium rejected the caller-provided user-session token."""


def generate_cf_control(now_ts=None, weekday_override=None, rand_tag=None):
    """Anizium istemci protokolünün beklediği günlük XOR Cf-Control başlığını üretir."""
    if weekday_override:
        weekday = str(weekday_override).strip().lower()
    else:
        now_ist = datetime.now(timezone(timedelta(hours=3)))
        weekday = now_ist.strftime("%A").lower()
    if rand_tag is None:
        chars = "abcdefghijklmnopqrstuvwxyz0123456789"
        rand_tag = "".join(random.choice(chars) for _ in range(6))
    ts = int((time.time() if now_ts is None else now_ts) * 1000)
    payload = ('{"%s":%d}' % (rand_tag, ts)).encode("utf-8")
    key = ("%s_%s" % (_TOKEN_KEY, weekday)).encode("utf-8")
    return bytes(b ^ key[i % len(key)] for i, b in enumerate(payload)).hex()


def _headers(cfg, with_session=False):
    h = {
        "Cf-Control": generate_cf_control(),
        "device": "browser",
        "site": "main",
        "language": "tr",
        "Origin": WEB_BASE,
        "Referer": WEB_BASE + "/",
        "Accept": "application/json",
    }
    if with_session:
        sess = (cfg.get("anizium_session") or "").strip() or DEFAULT_SESSION
        h["user-session"] = sess
        prof = (cfg.get("anizium_profile") or "").strip() or DEFAULT_PROFILE
        h["user-profile"] = prof
    return h


def _api_json(http, url, cfg):
    try:
        return http.get_json(url, headers=_headers(cfg, with_session=True))
    except HttpError as e:
        if e.code == 401:
            raise AniziumSessionError("Anizium oturumu reddedildi (401) — paket varsayılanı çalışmadı; kendi user-session değerini gir")
        raise


def _is_tr_lang(lang, label=""):
    low = ("%s %s" % (lang or "", label or "")).strip().lower()
    if not low:
        return True
    if any(k in low for k in ("türkçe", "turkce", "turkish", "tr-tr", "tr_tr")):
        return True
    tokens = re.findall(r"[a-z]+", low)
    if any(t in ("tr", "tur") for t in tokens):
        return True
    if any(t in ("en", "eng", "english", "ingilizce", "jp", "jpn", "japanese", "ar", "es", "fr", "de") for t in tokens):
        return False
    return True


def _vtt_to_srt(raw_bytes):
    """WebVTT altyazısını standart SRT biçimine dönüştürür."""
    text = raw_bytes.decode("utf-8-sig", "replace").replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    cues = []
    i = 0
    n = len(lines)
    ts_re = re.compile(
        r"^\s*(?:(\d{1,2}):)?(\d{2}):(\d{2})[.,](\d{3})\s*-->\s*(?:(\d{1,2}):)?(\d{2}):(\d{2})[.,](\d{3})"
    )
    while i < n:
        m = ts_re.match(lines[i])
        if not m:
            i += 1
            continue
        h1 = int(m.group(1) or 0)
        h2 = int(m.group(5) or 0)
        ts = "%02d:%s:%s,%s --> %02d:%s:%s,%s" % (
            h1, m.group(2), m.group(3), m.group(4),
            h2, m.group(6), m.group(7), m.group(8),
        )
        i += 1
        body = []
        while i < n and lines[i].strip() != "":
            # VTT stil/konum etiketlerini sadeleştir, <i>/<b> koru
            ln = re.sub(r"</?c(?:\.[^>]*)?>", "", lines[i])
            body.append(ln)
            i += 1
        if body:
            cues.append("%d\n%s\n%s" % (len(cues) + 1, ts, "\n".join(body)))
    if not cues:
        return raw_bytes
    return ("\n\n".join(cues) + "\n").encode("utf-8")


def _extract_episodes(details):
    """Anizium /anime/get JSON yapısından (sezon_no, bolum_dict) listesi çıkarır."""
    data = details.get("data") if isinstance(details, dict) else None
    if not isinstance(data, dict):
        data = details if isinstance(details, dict) else {}

    out = []
    seasons = data.get("seasons")
    if isinstance(seasons, list) and seasons:
        for idx, sn in enumerate(seasons, 1):
            if not isinstance(sn, dict):
                continue
            snum = sn.get("number") or sn.get("season_number") or sn.get("season") or idx
            try:
                snum = int(snum)
            except Exception:
                snum = idx
            for ep in sn.get("episodes") or []:
                if isinstance(ep, dict):
                    out.append((snum, ep))
    if not out and isinstance(data.get("episodes"), list):
        for ep in data.get("episodes") or []:
            if isinstance(ep, dict):
                snum = ep.get("season") or ep.get("season_number") or 1
                try:
                    snum = int(snum)
                except Exception:
                    snum = 1
                out.append((snum, ep))
    return out


def _collect_subtitles(node, group_hint="", out=None):
    """Anizium /anime/source JSON ağacından YALNIZCA altyazı nesnelerini toplar."""
    if out is None:
        out = []
    if isinstance(node, dict):
        hint = (
            node.get("name") or node.get("title") or node.get("fansub")
            or node.get("group") or node.get("translator") or group_hint
        )
        subs = node.get("subtitles")
        if isinstance(subs, list):
            for s in subs:
                if not isinstance(s, dict):
                    continue
                url = str(s.get("url") or s.get("file") or s.get("src") or s.get("link") or "").strip()
                if not url:
                    continue
                if url.startswith("//"):
                    url = "https:" + url
                elif url.startswith("/"):
                    url = WEB_BASE + url
                parsed_url = urllib.parse.urlsplit(url)
                if parsed_url.scheme != "https" or not parsed_url.netloc:
                    continue
                lang = s.get("lang") or s.get("language") or s.get("code") or ""
                label = s.get("label") or s.get("name") or s.get("title") or ""
                if not _is_tr_lang(lang, label):
                    continue
                out.append({
                    "url": url,
                    "lang": str(lang or "tr"),
                    "label": str(label or "Türkçe"),
                    "group": str(s.get("group") or hint or ""),
                })
        for k, v in node.items():
            if k == "subtitles":
                continue
            if isinstance(v, (dict, list)):
                _collect_subtitles(v, hint, out)
    elif isinstance(node, list):
        for item in node:
            _collect_subtitles(item, group_hint, out)
    return out


def _pick_episode(episodes, q):
    if not episodes:
        return None, None
    want_ep = q.episode
    want_se = q.season
    # Never silently return the first episode for a film/title-only query. A
    # single entry can represent a movie; multiple entries require an episode.
    if want_ep is None:
        return episodes[0] if len(episodes) == 1 else (None, None)
    # Önce sezon + bölüm tam eşleşme
    for snum, ep in episodes:
        try:
            enum = int(ep.get("number") or ep.get("episode") or 0)
        except Exception:
            enum = 0
        if enum == want_ep and (want_se is None or snum == want_se):
            return snum, ep
    # Tek sezonlu / mutlak bölüm numaralı anime yedeği
    for snum, ep in episodes:
        try:
            enum = int(ep.get("number") or ep.get("episode") or 0)
        except Exception:
            enum = 0
        if enum == want_ep:
            return snum, ep
    return None, None


def _source_url(base, episode_id, server, season, episode, premium):
    """Build the source request used by the Cloudstream loader (video is not fetched)."""
    params = [("id", episode_id), ("plan", "premium" if premium else "standart")]
    if premium:
        params.extend((("season", season), ("episode", episode)))
    params.append(("server", server))
    return base + "/anime/source?" + urllib.parse.urlencode(params)


def search(http, q, cfg):
    if not (q.title or "").strip():
        return []

    base = (cfg.get("anizium_api_base") or API_BASE).rstrip("/")
    search_url = "%s/page/search?value=%s" % (base, urllib.parse.quote(q.title))
    data = _api_json(http, search_url, cfg)
    page = (data.get("page") or {}) if isinstance(data, dict) else {}
    rows = page.get("data") or (data.get("data") if isinstance(data, dict) else None) or []
    if not isinstance(rows, list) or not rows:
        return []

    matched_anime = None
    for row in rows[:8]:
        if not isinstance(row, dict):
            continue
        names = " ".join(str(row.get(k) or "") for k in ("name", "name_short", "name_tr", "name_jp"))
        if title_matches(q, names):
            matched_anime = row
            break
    if not matched_anime:
        return []

    anime_id = str(matched_anime.get("ID") or matched_anime.get("id") or "").strip()
    anime_name = (matched_anime.get("name") or matched_anime.get("name_short") or q.title).strip()
    if not anime_id:
        return []

    details = _api_json(http, "%s/anime/get?id=%s" % (base, urllib.parse.quote(anime_id)), cfg)
    episodes = _extract_episodes(details)
    snum, ep = _pick_episode(episodes, q)
    if not ep:
        return []

    ep_id = str(ep.get("ID") or ep.get("id") or "").strip()
    ep_num = ep.get("number") or q.episode
    ep_title = (ep.get("name") or "").strip()
    if not ep_id:
        return []

    # The plugin's loadLinks implementation queries source servers 1, 2, and 4,
    # using the premium plan for episode IDs. Parse subtitle metadata only; never
    # request or resolve the video items returned alongside it.
    premium = q.episode is not None
    if premium and (snum is None or ep_num is None):
        raise ProviderError("Anizium bölüm eşleşmesinde sezon/bölüm bilgisi eksik")
    subs = []
    last_error = None
    for server in (1, 2, 4):
        url = _source_url(base, ep_id, server, snum or 1, ep_num or 1, premium)
        try:
            src = _api_json(http, url, cfg)
        except AniziumSessionError:
            raise
        except ProviderError as e:
            last_error = e
            continue
        subs.extend(_collect_subtitles(src))
    if not subs and last_error is not None:
        raise ProviderError("Anizium kaynak sunucularına erişilemedi: %s" % str(last_error))
    items = []
    seen = set()
    sef = (matched_anime.get("sef") or "").strip()
    page_url = "%s/anime/%s" % (WEB_BASE, sef) if sef else WEB_BASE

    for idx, sub in enumerate(subs, 1):
        u = sub["url"]
        if u in seen:
            continue
        seen.add(u)
        ext_m = _SUB_EXT_RE.search(u)
        ext = (ext_m.group(1).lower() if ext_m else "srt")
        group = sub.get("group") or ""
        lbl = sub.get("label") or "Türkçe"
        rel_parts = [anime_name]
        if ep_num is not None:
            rel_parts.append("S%02dE%02d" % (int(snum or 1), int(ep_num)))
        if ep_title:
            rel_parts.append(ep_title)
        if group and group.lower() not in anime_name.lower():
            rel_parts.append(group)
        if lbl and lbl.lower() not in ("türkçe", "turkce", "tr"):
            rel_parts.append(lbl)
        release = " · ".join(rel_parts)

        items.append({
            "provider": NAME,
            "id": "%s:%s:%d" % (anime_id, ep_id, idx),
            "release": release,
            "releases": [release],
            "filename": "%s.%s" % (re.sub(r"[^\w.-]+", "_", release)[:80], ext),
            "title": anime_name,
            "year": matched_anime.get("release_year") or q.year,
            "author": group,
            "fps": None,
            "hi": False,
            "machine": False,
            "pack": False,
            "season": int(snum) if snum is not None else q.season,
            "episode": int(ep_num) if ep_num is not None else q.episode,
            "downloads": 0,
            "url": u,
            "page": page_url,
            "note": "Anizium (%s)" % ext.upper(),
        })
    return items


def download(http, item, cfg):
    url = (item.get("url") or "").strip()
    if not url:
        raise ProviderError("Anizium altyazı bağlantısı boş")
    parsed_url = urllib.parse.urlsplit(url)
    if parsed_url.scheme != "https" or not parsed_url.netloc:
        raise ProviderError("Anizium altyazı bağlantısı geçersiz")
    resp = http.get(url, headers={
        "Origin": WEB_BASE,
        "Referer": WEB_BASE + "/",
        "Accept": "*/*",
    })
    data = resp.body
    if not data:
        raise ProviderError("Anizium altyazı dosyası boş geldi")
    if data[:512].lstrip().lower().startswith((b"<!doctype html", b"<html")):
        raise ProviderError("Anizium altyazı yerine bir web sayfası döndürdü")

    fname = item.get("filename") or os.path.basename(urllib.parse.urlparse(url).path) or "anizium.srt"
    head = data[:64].lstrip(b"\xef\xbb\xbf \t\r\n")
    if head.startswith(b"WEBVTT") or fname.lower().endswith(".vtt"):
        data = _vtt_to_srt(data)
        fname = re.sub(r"(?i)\.vtt$", ".srt", fname)
        if not fname.lower().endswith(".srt"):
            fname += ".srt"
    elif head.startswith(b"[Script Info]") or b"\n[Events]" in data[:4096]:
        if not fname.lower().endswith((".ass", ".ssa")):
            fname = re.sub(r"(?i)\.[a-z0-9]+$", ".ass", fname)
    return data, fname
