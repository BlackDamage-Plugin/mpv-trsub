# -*- coding: utf-8 -*-
"""
planetdp.org — Türkçe altyazı sitesi (eski divxplanet ekibi).

Akış:
  1. GET /movie/search/?title=<başlık>  → film listesi veya direkt film sayfası
  2. Film sayfasındaki tabloda /subtitle/... satırlarını ayrıştır (dil, fps, sürüm)
  3. İndirme: altyazı sayfasındaki _token + rel-id + rel-tag → POST /subtitle/download (cookie'li)

Site yapısı değişirse ayrıştırma boş döner; o zaman menüde "tarayıcıda aç" seçeneği çıkar.
"""
import re
import urllib.parse

from core import (ProviderError, SkipProvider, strip_tags, norm, to_int, to_float, YEAR_RE,
                  is_cloudflare_challenge, html_unescape, episode_in_name, log)

NAME = "planetdp"
LABEL = "PlanetDP"
BASE = "https://www.planetdp.org"


def _pick_movie(html, q):
    cands = []
    seen = set()
    for m in re.finditer(r'href="(?:https?://(?:www\.)?planetdp\.org)?(/movie/([^"/?#]+))"[^>]*>(.*?)</a>(.{0,200})', html, re.S):
        href, slug, text, after = m.groups()
        if href in seen or slug in ("search",):
            continue
        seen.add(href)
        txt = strip_tags(text)
        ym = YEAR_RE.search(txt) or YEAR_RE.search(strip_tags(after)) or YEAR_RE.search(slug)
        cands.append({"href": href, "slug": slug, "text": txt, "year": to_int(ym.group(1)) if ym else None})
    if not cands:
        return None
    qt = norm(q.title)
    qtoks = set(qt.split())

    def score(c):
        s = 0
        sn = norm(c["slug"].replace("-", " "))
        sn = re.sub(r"\b(19|20)\d{2}\b", "", sn).strip()
        if sn == qt or norm(c["text"]) == qt:
            s += 50
        s += len(qtoks & set(sn.split())) * 5
        if q.year and c["year"]:
            s += 20 if abs(c["year"] - q.year) <= 1 else -25
        return s

    cands.sort(key=score, reverse=True)
    return cands[0]["href"] if score(cands[0]) > 0 else None


def _parse_rows(html, q):
    items = []
    seen = set()
    # her altyazı satırı: /subtitle/<slug> linki içeren <tr> ... sonraki <tr> (sürüm bilgisi)
    trs = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)
    for i, tr in enumerate(trs):
        m = re.search(r'href="(?:https?://(?:www\.)?planetdp\.org)?(/subtitle/[^"#?]+)"[^>]*>(.*?)</a>', tr, re.S)
        if not m:
            continue
        href, text = m.group(1), strip_tags(m.group(2))
        if href in seen:
            continue
        seen.add(href)
        low = tr.lower()
        # dil: Türkçe mi?
        lang_m = re.search(r'itemprop="subtitleLanguage"[^>]*>(.*?)<', tr, re.S)
        lang = strip_tags(lang_m.group(1)) if lang_m else ""
        if lang:
            if "türk" not in lang.lower() and "turk" not in lang.lower():
                continue
        elif re.search(r"flags?/(en|gb|us|de|fr|es|it|ru)\.", low) and not re.search(r"flags?/tr\.", low):
            continue
        fps_m = re.search(r't-content3[^>]*>(.*?)</td>', tr, re.S)
        fps = to_float(strip_tags(fps_m.group(1))) if fps_m else None
        trans_m = re.search(r'/user/[^"]+"[^>]*>(.*?)</a>', tr, re.S) or re.search(r'/translator/[^"]+"[^>]*>(.*?)</a>', tr, re.S)
        translator = strip_tags(trans_m.group(1)) if trans_m else ""
        # sezon/bölüm "S:1 - B:5" / "S:1 - B:Paket"
        season = episode = None
        pack = False
        sb = re.search(r"S\s*:\s*(\d+)\s*[-,|]\s*B\s*:\s*([^<\s]+)", strip_tags(tr))
        if sb:
            season = to_int(sb.group(1))
            if "paket" in sb.group(2).lower():
                pack = True
            else:
                episode = to_int(re.sub(r"[^\d]", "", sb.group(2)) or "x")
        release = ""
        if i + 1 < len(trs):
            nxt = strip_tags(trs[i + 1])
            rm = re.search(r"S[üu]r[üu]m\s*:\s*(.*?)(?:Not\s*:|$)", nxt)
            if rm:
                release = rm.group(1).strip()
        if q.episode is not None:
            if episode is not None and episode != q.episode:
                continue
            if season is not None and q.season is not None and season != q.season:
                continue
            if episode is None and not pack:
                se2, ep2 = episode_in_name(release or text)
                if ep2 is not None and ep2 != q.episode:
                    continue
        releases = [x.strip() for x in re.split(r"\s*[/,]\s*", release) if x.strip()]
        items.append({
            "provider": NAME,
            "id": href,
            "release": releases[0] if releases else text,
            "releases": releases[1:],
            "title": q.title,
            "year": None,
            "author": translator,
            "fps": fps,
            "hi": False,
            "machine": False,
            "pack": pack,
            "season": season,
            "episode": episode,
            "downloads": 0,
            "url": BASE + href,
            "page": BASE + href,
            "note": text if (text and text != (releases[0] if releases else "")) else "",
        })
    return items


def search(http, q, cfg):
    if not q.title:
        return []
    url = BASE + "/movie/search?" + urllib.parse.urlencode({"title": q.title})
    r = http.get(url, headers={"Accept": "text/html,*/*"})
    html = r.text
    if is_cloudflare_challenge(html):
        raise ProviderError("PlanetDP: Cloudflare doğrulaması — tarayıcıdan bir kez aç")
    # PlanetDP 2026 itibarıyla statik arşive dönüştü (arama çalışmıyor, tüm linkler href="/")
    if 'action="../movie/search"' in html and 'class="page-link" href="/"' in html and "/subtitle/" not in html:
        raise SkipProvider("PlanetDP kapalı (statik arşiv — arama/indirme devre dışı)")
    page_url = r.url
    if "/subtitle/" not in html:
        href = _pick_movie(html, q)
        if not href:
            return []
        page_url = BASE + href
        html = http.get_text(page_url, headers={"Accept": "text/html,*/*"})
    items = _parse_rows(html, q)
    if not items and "/subtitle/" in html:
        items.append({
            "provider": NAME, "id": "page", "release": "Sayfayı tarayıcıda aç (otomatik ayrıştırılamadı)",
            "title": q.title, "url": page_url, "page": page_url, "browser_only": True, "note": "",
        })
    return items


def download(http, item, cfg):
    page = http.get_text(item["url"], headers={"Accept": "text/html,*/*"})
    if is_cloudflare_challenge(page):
        raise ProviderError("PlanetDP: Cloudflare doğrulaması — tarayıcıdan indir")
    tok = re.search(r'name="_token"\s+value="([^"]+)"', page) or re.search(r'value="([^"]+)"\s+name="_token"', page)
    sid = re.search(r'rel-id="([^"]+)"', page)
    key = re.search(r'rel-tag="([^"]+)"', page)
    if not (tok and sid and key):
        if re.search(r"(?i)giri[şs] yap|login|üye ol", page):
            raise ProviderError("PlanetDP: indirme için üye girişi istiyor — tarayıcıda aç")
        raise ProviderError("PlanetDP: indirme formu bulunamadı — tarayıcıda aç")
    r = http.post(BASE + "/subtitle/download",
                  {"_token": tok.group(1), "_method": "POST", "subtitle_id": sid.group(1),
                   "uniquekey": key.group(1), "filepath": ""},
                  headers={"Origin": BASE, "Accept": "*/*", "X-Requested-With": "XMLHttpRequest"},
                  referer=item["url"])
    body = r.body
    if not body or b"<html" in body[:500].lower():
        raise ProviderError("PlanetDP: dosya yerine sayfa döndü (üyelik gerekebilir) — tarayıcıda aç")
    return body, r.filename or "planetdp.zip"
