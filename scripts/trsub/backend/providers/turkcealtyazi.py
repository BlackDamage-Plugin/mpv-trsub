# -*- coding: utf-8 -*-
"""
turkcealtyazi.org — Türkiye'nin en büyük altyazı arşivi.

Akış:
  1. GET /find.php?find=<başlık yıl>&cat=sub  → tek sonuçsa film sayfasına yönlendirir (/mov/<imdb>/slug.html)
  2. Film/dizi sayfasındaki altyazı satırlarını (flagtr, alfps, alindirme, ripdiv, alcd) ayrıştır
  3. İndirme: altyazı sayfasındaki form (idid/altid/sidid) → POST /ind → zip

Not: Site Türkiye'de erişime engelli (BTK). DNS değiştirmek (1.1.1.1 / 8.8.8.8) veya
trsub.conf içinde proxy ayarlamak gerekebilir.
"""
import re
import urllib.parse

from core import (ProviderError, strip_tags, norm, tokens, to_int, to_float,
                  is_cloudflare_challenge, html_unescape, title_matches, YEAR_RE, log,
                  resolve_imdb_id)

NAME = "turkcealtyazi"
LABEL = "TürkçeAltyazı"
BASE = "https://turkcealtyazi.org"


def _find(http, query):
    url = BASE + "/find.php?" + urllib.parse.urlencode({"find": query, "cat": "sub"})
    r = http.get(url, headers={"Accept": "text/html,*/*"})
    html = r.text
    if is_cloudflare_challenge(html):
        raise ProviderError("TürkçeAltyazı: Cloudflare doğrulaması — tarayıcıdan bir kez aç")
    return r.url, html


def _pick_page(html, q):
    """Arama sonuç listesinden en uygun /mov/ linkini seç."""
    # Yan menüdeki "Bugün/Bu Hafta" popüler listelerini dışla
    body = html
    bstart = body.lower().find("<body")
    if bstart > 0:
        body = body[bstart:]
    for cut in ('class="ana-sag-blok"', "Film Altyazıları"):
        idx = body.find(cut)
        if idx > 0:
            body = body[:idx]

    by_href = {}
    order = []
    for m in re.finditer(r'href="(?:https?://turkcealtyazi\.org)?(/mov/(\d+)/([^"/]+)\.html)"[^>]*>(.*?)</a>', body, re.S):
        href, mid, slug, text = m.groups()
        after = body[m.end():m.end() + 220]
        txt = strip_tags(text)
        after_txt = strip_tags(after)
        ym = YEAR_RE.search(after_txt) or YEAR_RE.search(txt)
        year = to_int(ym.group(1)) if ym else None
        is_tv = bool(re.search(r"(?i)tv[- ]?series|mini[- ]?series", slug)
                     or re.search(r"(?i)\btv\s+dizisi\b|\bdizi(si)?\b", after_txt[:80]))
        entry = {"href": href, "slug": slug, "text": txt, "after": after_txt, "year": year, "is_tv": is_tv}
        if href not in by_href:
            by_href[href] = entry
            order.append(href)
        else:
            # İlk link genelde afiş resmi (metin boş), ikinci link başlık+yıl+tür taşır
            prev = by_href[href]
            if not prev["text"] and txt:
                by_href[href] = entry
            else:
                if not prev["year"] and year:
                    prev["year"] = year
                if is_tv:
                    prev["is_tv"] = True

    cands = [by_href[h] for h in order]
    if not cands:
        return None
    qt = norm(q.title)
    qtoks = set(qt.split())

    def score(c):
        s = 0
        slug_n = norm(c["slug"].replace("-", " "))
        slug_n = re.sub(r"\b(?:tv|mini)\s+series\b", "", slug_n).strip()
        slug_n = re.sub(r"\s?\d$", "", slug_n).strip()  # ballerina1 → ballerina
        txt_n = norm(c["text"])
        if slug_n == qt or (txt_n and txt_n == qt):
            s += 50
        overlap = max(len(qtoks & set(slug_n.split())), len(qtoks & set(txt_n.split())))
        if overlap == 0:
            return -100
        s += overlap * 6
        if q.is_series:
            s += 35 if c["is_tv"] else -25
        else:
            s += 10 if not c["is_tv"] else -20
        if q.year and c["year"]:
            s += 20 if abs(c["year"] - q.year) <= 1 else -25
        return s

    cands.sort(key=score, reverse=True)
    best = cands[0]
    if score(best) <= 0:
        return None
    if not (title_matches(q, best["text"]) or title_matches(q, best["slug"].replace("-", " "))):
        return None
    return best["href"]


def _find_imdb(http, imdb_id):
    """IMDb ID ile doğrudan arama: /find.php?cat=sub&find=tt1234567
    Tek sonuçsa film sayfasına yönlendirir, çok sonuçsa liste döner."""
    url = BASE + "/find.php?" + urllib.parse.urlencode({"cat": "sub", "find": imdb_id})
    r = http.get(url, headers={"Accept": "text/html,*/*"})
    html = r.text
    if is_cloudflare_challenge(html):
        raise ProviderError("TürkçeAltyazı: Cloudflare doğrulaması — tarayıcıdan bir kez aç")
    return r.url, html


def _find_filtre(http, q):
    """Başlık araması bulunamadığında /filtre.php (yıl + tip filtreli gelişmiş arama).
    Türkçe olmayan başlıklarda ve yeniden adlandırılmış dizilerde kurtarıcı."""
    params = {
        "tur": "", "tur2": "", "yil": "", "yil2": "", "ulke": "", "dil": "",
        "sira": "3", "o": "2", "fragman": "3",
        "tip": "2" if q.is_series else "1",
        "taplimit": "0", "taolimit": "0", "plimit": "0", "olimit": "0",
        "find": q.title,
    }
    if q.year:
        params["yil"] = params["yil2"] = str(q.year)
    url = BASE + "/filtre.php?" + urllib.parse.urlencode(params)
    r = http.get(url, headers={"Accept": "text/html,*/*"})
    html = r.text
    if is_cloudflare_challenge(html):
        raise ProviderError("TürkçeAltyazı: Cloudflare doğrulaması — tarayıcıdan bir kez aç")
    return r.url, html


def _page_matches(html, page_url, q):
    """Yönlendirilen /mov/ sayfası gerçekten aranan film/dizi mi kontrol et.
    (find.php 0 sonuçta bazen rastgele bir filme yönlendiriyor.)"""
    if not q.title:
        return True
    slug_m = re.search(r"/mov/\d+/([^/]+)\.html", page_url or "")
    slug_txt = re.sub(r"\b(?:tv|mini)\s+series\b", "", (slug_m.group(1).replace("-", " ") if slug_m else ""), flags=re.I)
    slug_txt = re.sub(r"\s?\d$", "", slug_txt).strip()
    h1_m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
    h1_txt = strip_tags(h1_m.group(1)) if h1_m else ""
    t_m = re.search(r"<title[^>]*>(.*?)</title>", html, re.S)
    t_txt = strip_tags(t_m.group(1)) if t_m else ""
    return any(title_matches(q, x) for x in (slug_txt, h1_txt, t_txt) if x)


def _page_year(html):
    m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
    if m:
        ym = YEAR_RE.search(strip_tags(m.group(1)))
        if ym:
            return to_int(ym.group(1))
    return None


def _parse_rows(html, q, page_url):
    """Film/dizi sayfasındaki altyazı satırlarını ayrıştır."""
    # sadece gövdedeki altyazı listesi bölümüne odaklan (<head> içindeki CSS'i atla)
    bstart = html.lower().find("<body")
    body = html[bstart:] if bstart > 0 else html
    start = body.find('class="altyazi-list-wrapper"')
    if start < 0:
        start = body.find("altyazi-list-wrapper")
    block = body[max(0, start - 200):] if start >= 0 else body
    for cut in ("Forumdan Benzer", 'class="ana-sag-blok"'):
        end = block.find(cut)
        if end > 0:
            block = block[:end]

    links = [(m.start(), m.group(1), m.group(2)) for m in re.finditer(r'href="(/sub/(\d+)/[^"]+)"', block)]
    items = []
    seen = set()
    for i, (pos, href, sid) in enumerate(links):
        if sid in seen:
            continue
        seen.add(sid)
        # bu satırın segmenti: bu linkten, farklı id'li sonraki linke kadar
        nxt = len(block)
        for pos2, href2, sid2 in links[i + 1:]:
            if sid2 != sid:
                nxt = pos2
                break
        seg = block[pos:nxt]          # satırda link ilk sütundadır (alisim), diğer sütunlar sonra gelir
        if "flagtr" not in seg:
            continue

        def div(cls):
            m = re.search(r'class="[^"]*\b%s\b[^"]*"[^>]*>(.*?)</div>' % cls, seg, re.S)
            return strip_tags(m.group(1)) if m else ""

        m = re.search(r'href="%s"[^>]*>(.*?)</a>' % re.escape(href), seg, re.S)
        link_text = strip_tags(m.group(1)) if m else ""
        fps = to_float(div("alfps"))
        dls = to_int(re.sub(r"[^\d]", "", div("alindirme")) or "0", 0)
        rip = div("ripdiv")
        cd = div("alcd")
        translator = div("alcevirmen") or div("alcev") or div("algonderen")
        season = episode = None
        pack = False
        cd_nums = re.findall(r"\d+", cd)
        if re.search(r"(?i)paket", cd):
            pack = True
            if cd_nums:
                season = to_int(cd_nums[0])
        elif len(cd_nums) >= 2:
            season, episode = to_int(cd_nums[0]), to_int(cd_nums[-1])
        # dizi filtreleri
        if q.episode is not None:
            if episode is not None and episode != q.episode:
                continue
            if season is not None and q.season is not None and season != q.season and not (pack and q.season is None):
                continue
        else:
            # film: çok CD'li altyazıları atla (cd "2" gibi)
            if len(cd_nums) == 1 and to_int(cd_nums[0]) not in (None, 1) and not re.search(r"(?i)sezon|b[oö]l[uü]m", cd):
                pass  # CD sayısı 2+ → yine listeleyelim ama not düşelim
        releases = [x.strip() for x in re.split(r"\s*/\s*|\s*,\s*", rip) if x.strip()]
        # Aranan sürüm/grup varsa menüde görünmesi için öne al
        if releases and (q.group or q.source):
            gn = norm(q.group or "").replace("yts mx", "yts")
            sn = norm(q.source or "")
            def _rprio(x):
                xn = norm(x)
                if gn and (gn in xn or (gn.split() and gn.split()[0] in xn.split())):
                    return 0
                if sn and sn in xn:
                    return 1
                return 2
            releases_disp = sorted(releases, key=_rprio)
        else:
            releases_disp = releases
        if releases_disp:
            rip_disp = " / ".join(releases_disp)
            # Canlı TA'da link_text genelde sadece film/dizi adı; sürüm grupları ripdiv'de
            if link_text and norm(link_text) != norm(rip_disp):
                rel = "%s — %s" % (link_text, rip_disp)
            else:
                rel = rip_disp
        else:
            rel = link_text or q.title
        items.append({
            "provider": NAME,
            "id": sid,
            "release": rel,
            "releases": releases,
            "title": q.title,
            "year": None,
            "author": translator,
            "fps": fps,
            "hi": False,
            "machine": False,
            "pack": pack,
            "season": season,
            "episode": episode,
            "downloads": dls,
            "url": BASE + href,
            "page": BASE + href,
            "note": ("CD: %s" % cd) if (cd and q.episode is None and cd.strip() not in ("1", "")) else "",
        })
    return items


def search(http, q, cfg):
    if not q.title:
        return []

    page_url = None
    page_html = None

    def _accept(url, html):
        """Sayfa aranan içerik mi? Evet ise (url, html) döndür, değilse (None, None)."""
        if not html:
            return None, None
        if not _page_matches(html, url, q):
            return None, None
        py = _page_year(html)
        if q.year and py and abs(py - q.year) > 1 and not q.is_series:
            return None, None
        return url, html

    # 1) IMDb ID ile nokta atışı (en güvenilir; ada/yıla takılmaz)
    imdb_id = (q.imdb_id or "").strip()
    if not imdb_id:
        try:
            imdb_id = resolve_imdb_id(http, q, cfg) or ""
        except Exception:
            imdb_id = ""
    if imdb_id:
        try:
            final_url, html = _find_imdb(http, imdb_id)
            if re.search(r"/mov/\d+/", final_url):
                page_url, page_html = _accept(final_url, html)
            else:
                href = _pick_page(html, q)
                if href:
                    page_url, page_html = _accept(href, http.get_text(BASE + href) if href.startswith("/") else http.get_text(href))
        except ProviderError:
            raise
        except Exception as e:
            log("turkcealtyazi: imdb araması başarısız (%s), başlık aramasına geçiliyor" % e)

    # 2) Başlık (+yıl) ile klasik arama
    if not page_html:
        queries = []
        if q.year and not q.is_series:
            queries.append("%s %d" % (q.title, q.year))
        queries.append(q.title)
        for qs in queries:
            final_url, html = _find(http, qs)
            if re.search(r"/mov/\d+/", final_url):
                page_url, page_html = _accept(final_url, html)
            else:
                href = _pick_page(html, q)
                if href:
                    page_url, page_html = _accept(BASE + href, http.get_text(BASE + href))
            if page_html:
                break

    # 3) /filtre.php — gelişmiş arama (yıl + film/dizi tipi filtreli)
    if not page_html and q.title:
        try:
            final_url, html = _find_filtre(http, q)
            hrefs = re.findall(r'href="(?:https?://turkcealtyazi\.org)?(/mov/\d+/[^"\']+?\.html)"', html)
            seen = []
            for h in hrefs:
                if h not in seen:
                    seen.append(h)
            for h in seen[:4]:
                url = h if h.startswith("http") else BASE + h
                page_url, page_html = _accept(url, http.get_text(url))
                if page_html:
                    break
        except ProviderError:
            raise
        except Exception as e:
            log("turkcealtyazi: filtre.php araması başarısız (%s)" % e)

    if not page_html:
        return []
    if is_cloudflare_challenge(page_html):
        raise ProviderError("TürkçeAltyazı: Cloudflare doğrulaması — tarayıcıdan bir kez aç")

    items = _parse_rows(page_html, q, page_url)
    if not items and "/sub/" in page_html:
        # ayrıştırma başarısız ama sayfa var → tarayıcıda aç seçeneği
        items.append({
            "provider": NAME, "id": "page", "release": "Sayfayı tarayıcıda aç (otomatik ayrıştırılamadı)",
            "title": q.title, "url": page_url, "page": page_url, "browser_only": True, "note": "",
        })
    return items


def download(http, item, cfg):
    page = http.get_text(item["url"], headers={"Accept": "text/html,*/*"})
    if is_cloudflare_challenge(page):
        raise ProviderError("TürkçeAltyazı: Cloudflare doğrulaması — tarayıcıdan indir")
    m = re.search(r'<form[^>]*action="/ind"[^>]*>(.*?)</form>', page, re.S)
    form = m.group(1) if m else page

    def inp(name):
        mm = re.search(r'name="%s"[^>]*value="([^"]*)"' % name, form) or \
             re.search(r'value="([^"]*)"[^>]*name="%s"' % name, form)
        return mm.group(1) if mm else ""

    idid, altid, sidid = inp("idid"), inp("altid"), inp("sidid")
    if not altid or not sidid:
        raise ProviderError("TürkçeAltyazı: indirme formu bulunamadı (site yapısı değişmiş olabilir) — tarayıcıda aç")
    r = http.post(BASE + "/ind", {"idid": idid or altid, "altid": altid, "sidid": sidid},
                  headers={"Origin": BASE, "Accept": "application/zip,application/octet-stream,*/*"},
                  referer=item["url"])
    body = r.body
    if not body or (body[:4] not in (b"PK\x03\x04", b"Rar!") and b"<html" in body[:500].lower()):
        raise ProviderError("TürkçeAltyazı: zip yerine sayfa döndü (üyelik/limit) — tarayıcıda aç")
    return body, r.filename or ("ta_%s.zip" % item["id"])
