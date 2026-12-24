"""GURKAN AI URL toplayici: siteler.txt -> urls.txt
Satir bicimleri:
  https://site.com /yol_oneki 50                      (sitemap'ten)
  link https://site.com/dizin.html /yol_oneki 50      (sayfadaki linklerden)
"""
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests

KLASOR = Path(__file__).resolve().parent
UA = 'GurkanAI-Bilgi-Bot/1.0 (kisisel arastirma)'
DOSYA_UZANTI = re.compile(r'\.(xml|pdf|png|jpg|jpeg|gif|svg|zip|txt|json)$', re.I)
GURULTU = re.compile(r'(genindex|modindex|/search|_sources|/index\.html$)', re.I)


def get(url):
    r = requests.get(url, headers={'User-Agent': UA}, timeout=30)
    r.raise_for_status()
    return r.content


def sitemap_bul(kok):
    bulunan = []
    try:
        robots = get(kok + '/robots.txt').decode('utf-8', 'replace')
        bulunan = re.findall(r'(?im)^\s*sitemap:\s*(\S+)', robots)
    except Exception:
        pass
    return bulunan or [kok + '/sitemap.xml']


def oku(sm, derinlik=0, gorulen=None):
    gorulen = gorulen if gorulen is not None else set()
    if sm in gorulen or derinlik > 3:
        return []
    gorulen.add(sm)
    try:
        kok = ET.fromstring(get(sm))
    except Exception as e:
        print(f'   okunamadi: {sm} ({e})')
        return []
    locs = [e.text.strip() for e in kok.iter() if e.tag.endswith('loc') and e.text]
    if kok.tag.endswith('sitemapindex'):
        sonuc = []
        for l in locs:
            sonuc += oku(l, derinlik + 1, gorulen)
        return sonuc
    return locs


def linklerden(sayfa):
    html = get(sayfa).decode('utf-8', 'replace')
    host = urlparse(sayfa).netloc
    sonuc = []
    for h in re.findall(r'href=["\']([^"\']+)["\']', html):
        tam = urljoin(sayfa, h).split('#')[0]
        if urlparse(tam).netloc == host:
            sonuc.append(tam)
    return sonuc


def main():
    siteler = KLASOR / 'siteler.txt'
    if not siteler.is_file():
        print('siteler.txt yok.')
        return
    hedef = KLASOR / 'urls.txt'
    mevcut = set(hedef.read_text(encoding='utf-8').split()) if hedef.is_file() else set()
    toplam = []

    for satir in siteler.read_text(encoding='utf-8').splitlines():
        p = satir.split()
        if not p:
            continue
        link_modu = p[0] == 'link'
        if link_modu:
            p = p[1:]
        if not p or not p[0].startswith('http'):
            continue
        onek = p[1] if len(p) > 1 else '/'
        limit = int(p[2]) if len(p) > 2 else 50
        print(f"\n{p[0]}  mod={'link' if link_modu else 'sitemap'}  onek={onek}  limit={limit}")

        adaylar = []
        try:
            if link_modu:
                adaylar = linklerden(p[0])
            else:
                for sm in sitemap_bul(p[0].rstrip('/')):
                    adaylar += oku(sm)
        except Exception as e:
            print(f'   hata: {e}')
            continue

        adaylar = [u for u in dict.fromkeys(adaylar)
                   if urlparse(u).path.startswith(onek)
                   and not DOSYA_UZANTI.search(u) and not GURULTU.search(u)
                   and u not in mevcut]
        secilen = adaylar[:limit]
        print(f'   uygun {len(adaylar)} sayfa, {len(secilen)} tanesi eklendi')
        toplam += secilen
        mevcut.update(secilen)

    if toplam:
        with hedef.open('a', encoding='utf-8') as f:
            f.write('\n' + '\n'.join(toplam) + '\n')
    print(f'\nOZET: urls.txt dosyasina {len(toplam)} yeni URL eklendi')


if __name__ == '__main__':
    main()