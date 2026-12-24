"""GURKAN AI not uretici v2: ham_kaynaklar/ -> LM Studio -> 3 kontrol -> not.
Kontrol 1: alinti kaynak metinde birebir var mi
Kontrol 2: alinti duz yazi mi (kod/cikti ornegi degil)
Kontrol 3: model hakem: alinti iddiayi acikca destekliyor mu"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
from pathlib import Path
from urllib.parse import urlparse

import requests

KLASOR = Path(__file__).resolve().parent
HAM = KLASOR / 'ham_kaynaklar'
API = 'http://localhost:1234/v1'
PARCA_BOY = 3500
MIN_ALINTI = 40
VARSAYILAN_CIKTI = 'uretilen_notlar'


def norm(s):
    s = (s.replace('\u2019', "'").replace('\u2018', "'")
          .replace('\u201c', '"').replace('\u201d', '"'))
    return re.sub(r'\s+', ' ', s).strip().lower()


def parcala(metin):
    parcalar, simdiki = [], ''
    for satir in metin.split('\n'):
        if simdiki and len(simdiki) + len(satir) > PARCA_BOY:
            parcalar.append(simdiki)
            simdiki = ''
        simdiki += satir + '\n'
    if simdiki.strip():
        parcalar.append(simdiki)
    return [p for p in parcalar if len(p) > 400]


def sec(parcalar, n):
    if len(parcalar) <= n:
        return parcalar
    return [parcalar[int(i * len(parcalar) / n)] for i in range(n)]


def model_adi():
    r = requests.get(f'{API}/models', timeout=10)
    r.raise_for_status()
    return r.json()['data'][0]['id']


def sohbet(model, istek, max_tokens):
    r = requests.post(f'{API}/chat/completions', timeout=300, json={
        'model': model,
        'messages': [{'role': 'user', 'content': istek}],
        'temperature': 0.1,
        'max_tokens': max_tokens,
    })
    r.raise_for_status()
    icerik = r.json()['choices'][0]['message']['content']
    return re.sub(r'<think>.*?</think>', '', icerik, flags=re.S)


def json_al(icerik):
    a, b = icerik.find('{'), icerik.rfind('}')
    if a < 0 or b < 0:
        return {}
    try:
        veri = json.loads(icerik[a:b + 1])
    except json.JSONDecodeError:
        return {}
    return veri if isinstance(veri, dict) else {}


def kod_gibi(a):
    a = a.strip()
    if '\n' in a or '#' in a:
        return True
    if a[:1] in '\'"' and a[-1:] in '\'"':
        return True
    if a[:1] in '@`{':
        return True
    if re.search(r'\bdef \w+\(|\bimport \w|\breturn\b|=\s*\w+\(|@\w+\.\w+', a):
        return True
    harf = sum(c.isalpha() or c in " ,.;:'-()\u2018\u2019" for c in a)
    return harf / max(len(a), 1) < 0.88


INGILIZCE = {'the', 'is', 'are', 'of', 'to', 'and', 'for', 'in', 'be', 'will',
             'that', 'this', 'with', 'it', 'as', 'by', 'or', 'not', 'if'}
BASLANGIC_YASAK = {'this', 'these', 'it', 'they', 'that', 'those', 'so', 'however',
                   'but', 'and', 'also', 'then', 'such', 'note', 'see', 'here', 'there'}
MUTLAK = ('kesinlikle', 'asla', 'hiçbir', 'hicbir', 'her zaman', 'sadece', 'yalnızca',
          'yalnizca', 'mutlaka', 'daima')
MUTLAK_KANIT = ('always', 'never', 'only', 'must', 'exactly', 'solely', 'none',
                'every', 'nothing', 'no ')


ETIKET = ('Warning', 'Note', 'Tip', 'Important', 'Example', 'Caution', 'Info', 'Deprecated')
BAGLAMSIZ = re.compile(r'\b(example below|following example|above|below|as shown|shown here)\b', re.I)


def ingilizce_mi(t):
    kelimeler = re.findall(r"[a-z']+", t.lower())
    return sum(k in INGILIZCE for k in kelimeler) >= 2


def tr_karakter_yok(t):
    return len(t) >= 80 and not re.search(r'[çğıöşüÇĞİÖŞÜ]', t)


def mutlak_kanitsiz(iddia, alinti):
    i, a = iddia.lower(), alinti.lower()
    return any(m in i for m in MUTLAK) and not any(k in a for k in MUTLAK_KANIT)


def cumleler(parca):
    metin = re.sub(r'\s+', ' ', parca)
    metin = metin.replace('|', ' ||| ').replace('\u00b6', ' ||| ')
    metin = re.sub(r'\s[-\u2013]\s(?=[A-Za-z_`])', ' ||| ', metin)
    adaylar = []
    onceki = ''
    for blok in metin.split('|||'):
        blok = blok.strip()
        if not blok:
            continue
        baglam = onceki if 0 < len(onceki) <= 40 else ''
        onceki = blok
        blok = blok.replace('i.e.', 'i\u00b7e\u00b7').replace('e.g.', 'e\u00b7g\u00b7')
        for c in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9])', blok):
            c = c.strip().replace('i\u00b7e\u00b7', 'i.e.').replace('e\u00b7g\u00b7', 'e.g.')
            for et in ETIKET:
                if c.startswith(et + ' '):
                    c = c[len(et) + 1:]
                    break
            if BAGLAMSIZ.search(c):
                continue
            kelimeler = c.split()
            if not 10 <= len(kelimeler) <= 40 or len(c) < MIN_ALINTI:
                continue
            if not (c[0].isupper() or c[0].isdigit()) or c[-1] not in '.!?':
                continue
            if kelimeler[0].lower().strip(',') in BASLANGIC_YASAK:
                continue
            if any(x in c for x in ('>>>', 'Traceback', '...', '\u2026')) or kod_gibi(c):
                continue
            adaylar.append({'c': c, 'b': baglam})
    if len(adaylar) > 14:
        adaylar = [adaylar[int(i * len(adaylar) / 14)] for i in range(14)]
    return adaylar


def sor(model, parca):
    adaylar = cumleler(parca)
    if len(adaylar) < 3:
        return []
    satirlar = []
    for n, x in enumerate(adaylar, 1):
        on = f"[baglam: {x['b']}] " if x['b'] else ''
        satirlar.append(f"{n}. {on}{x['c']}")
    istek = (
        "/no_think\n"
        "Asagida bir dokumantasyondan numarali Ingilizce cumleler var. Bazilarinin basinda "
        "[baglam: ...] etiketi var, bu cumlenin hangi secenek/baslik icin gecerli oldugunu gosterir.\n"
        "En fazla 4 tanesini sec: somut bilgi iceren (deger, kural, davranis, kisit) cumleleri. "
        "Giris, gezinme, ayni seyi tekrar eden ya da icerigi olmayan cumleleri secme.\n"
        "Her secim icin 'iddia' yaz: TURKCE, tek cumle, cumlenin soyledigini ozetle. "
        "Baglam etiketini iddiaya kopyalama; gerekirse baglami cumlenin icinde ifade et. Cumledeki KOSULLARI (dolu, bos, yalnizca ... ise) iddiada koru. "
        "Turkce karakterleri mutlaka kullan: ç ğ ı ö ş ü. "
        "Ingilizce cumleyi kopyalama; sadece kod, fonksiyon ve parametre adlari Ingilizce kalabilir. "
        "Cumlede olmayan hicbir ayrinti ekleme; 'garanti edilmez' gibi ifadeleri 'asla' ya da "
        "'kesinlikle' diye guclendirme.\n"
        'Sadece JSON dondur: {"secimler":[{"no":1,"iddia":"Turkce ozet cumlesi"}]}\n\n'
        + '\n'.join(satirlar)
    )
    secimler = json_al(sohbet(model, istek, 500)).get('secimler')
    if not isinstance(secimler, list):
        return []
    sonuc = []
    for x in secimler:
        if not isinstance(x, dict) or not isinstance(x.get('iddia'), str):
            continue
        try:
            no = int(x.get('no'))
        except (TypeError, ValueError):
            continue
        if not 1 <= no <= len(adaylar):
            continue
        iddia = re.sub(r'^\s*\[[^\]]{0,80}\]\s*', '', x['iddia']).strip()
        alinti = adaylar[no - 1]['c']
        if ingilizce_mi(iddia) or tr_karakter_yok(iddia) or mutlak_kanitsiz(iddia, alinti):
            continue
        sonuc.append({'iddia': iddia, 'alinti': alinti, 'baglam': adaylar[no - 1]['b']})
    return sonuc


def hakem(model, ciftler):
    onayli = []
    debug = os.environ.get('HAKEM_DEBUG') == '1'
    for i in range(0, len(ciftler), 6):
        grup = ciftler[i:i + 6]
        parcalar = []
        for n, c in enumerate(grup, 1):
            b = f"\n   BAGLAM: {c['baglam']}" if c.get('baglam') else ''
            parcalar.append(f"{n}. IDDIA: {c['iddia']}\n   ALINTI: {c['alinti']}{b}")
        istek = (
            "/no_think\n"
            "Asagida Turkce IDDIA'lar, Ingilizce ALINTI'lar ve bazen BAGLAM (alintinin ait "
            "oldugu secenek ya da baslik) var. Her madde icin karar ver: IDDIA, ALINTI'nin "
            "(ve BAGLAM'in) anlattigi seyi dogru ozetliyor mu?\n"
            "- true: ana fikir alintida var. Ceviri ve ozet farki sorun degil.\n"
            "- false: iddia alintida OLMAYAN bilgi, sayi ya da mekanizma ekliyor, alintiyla "
            "celisiyor veya alintinin anlamini degistiriyor.\n"
            "Ozellikle dikkat: 'garanti edilmez' ile 'cagrilmaz', 'olabilir' ile 'olur', "
            "'varsayilan' ile 'zorunlu' ayni sey degildir. Alintidaki KOSULU dusuren iddia da false: 'dolu bir cache'e yeni giris eklenirse' ile 'yeni giris eklenirse' ayni sey degildir. Iddiada 'kesinlikle, asla, her zaman, "
            "sadece' gibi mutlak bir ifade var ama alintida yoksa false de.\n"
            'Sadece JSON dondur: {"sonuc":[{"no":1,"destekliyor":true}]}\n\n'
            + '\n'.join(parcalar)
        )
        try:
            sonuc = json_al(sohbet(model, istek, 800)).get('sonuc')
        except Exception as e:
            print(f'   hakem hatasi: {e}')
            continue
        if not isinstance(sonuc, list):
            print('   hakem cevabi okunamadi')
            continue
        evet = set()
        for x in sonuc:
            if not isinstance(x, dict):
                continue
            try:
                no = int(x.get('no'))
            except (TypeError, ValueError):
                continue
            if not 1 <= no <= len(grup):
                continue
            ok = str(x.get('destekliyor')).strip().lower() == 'true'
            if debug:
                print(f"   [{'EVET ' if ok else 'HAYIR'}] {grup[no - 1]['iddia'][:75]} | {str(x.get('neden', ''))[:70]}")
            if ok:
                evet.add(no)
        onayli += [c for n, c in enumerate(grup, 1) if n in evet]
    return onayli


def dosya_adi(baslik, url):
    temiz = (re.sub(r'[<>:"/\\|?*\n\r]', '', baslik).strip()[:70]) or 'adsiz'
    host = urlparse(url).netloc.replace('www.', '')
    return f'{temiz} ({host}).md'


def not_yaz(veri, dogrulananlar):
    url = veri['url']
    govde = '\n'.join(
        f"- {'**' + d['baglam'] + ':** ' if d.get('baglam') else ''}{d['iddia']}\n  > {d['alinti']}"
        for d in dogrulananlar)
    return (
        '---\n'
        'durum: otomatik_kontrol_edildi\n'
        'kontrol: alinti_kaynakta_var + model_hakem_onayli\nyontem: v3\n'
        'kaynak_turu: web_sayfasi\n'
        f'kaynak_url: "{url}"\n'
        f"cekim_tarihi: {veri['cekim_tarihi']}\n"
        f"kaynak_metin_sha256: {veri['metin_sha256']}\n"
        f'onayli_iddia_sayisi: {len(dogrulananlar)}\n'
        'test_durumu: test_edilmedi\n'
        'tags:\n  - gurkan-ai\n  - kaynak-kontrollu\n  - otomatik\n'
        'kaynaklar:\n'
        f'  - "{url}"\n'
        '---\n\n'
        f"# {veri['baslik']}\n\n"
        '## Kaynakli bilgiler\n'
        f'{govde}\n\n'
        '## Kaynak\n'
        f'{url}\n'
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default=None)
    ap.add_argument('--max-parca', type=int, default=6)
    ap.add_argument('--en-az', type=int, default=3)
    ap.add_argument('--paralel', type=int, default=1)
    ap.add_argument('--cikti', default=VARSAYILAN_CIKTI)
    ap.add_argument('--sadece', nargs='*', default=None, help='url icinde gecen parca(lar)')
    args = ap.parse_args()
    test = args.cikti != VARSAYILAN_CIKTI

    try:
        model = args.model or model_adi()
    except Exception as e:
        print(f'LM Studio sunucusuna ulasilamadi ({e}). Sunucuyu baslattin mi, model yuklu mu?')
        return
    print(f'Model: {model}   cikti: {args.cikti}\n')

    cikti = KLASOR / args.cikti
    cikti.mkdir(exist_ok=True)
    ozet = {'yazildi': 0, 'yetersiz': 0, 'atlandi': 0}

    for dosya in sorted(HAM.glob('*.json')):
        veri = json.loads(dosya.read_text(encoding='utf-8'))
        veri['baslik'] = veri['baslik'].replace('\u00b6', '').strip()
        if args.sadece and not any(s in veri['url'] for s in args.sadece):
            continue
        hedef = cikti / dosya_adi(veri['baslik'], veri['url'])
        isaret = dosya.with_suffix('.islendi')
        if hedef.exists() or (isaret.exists() and not test):
            ozet['atlandi'] += 1
            print(f"[ATLANDI]  {veri['baslik'][:60]}")
            continue

        adaylar, gorulen = [], set()
        bulunamadi = kod_elenen = 0
        parcalar = sec(parcala(veri['metin']), args.max_parca)

        def _sor(pc):
            try:
                return sor(model, pc)
            except Exception as e:
                print(f'   model hatasi: {e}')
                return None

        with ThreadPoolExecutor(max_workers=max(args.paralel, 1)) as ex:
            sonuclar = list(ex.map(_sor, parcalar))
        for parca, gelenler in zip(parcalar, sonuclar):
            if gelenler is None:
                continue
            parca_n = norm(parca)
            for x in gelenler:
                alinti = x['alinti'].strip()
                n = norm(alinti)
                if len(alinti) < MIN_ALINTI or n not in parca_n or n in gorulen:
                    bulunamadi += 1
                    continue
                if kod_gibi(alinti):
                    kod_elenen += 1
                    continue
                gorulen.add(n)
                adaylar.append({'iddia': x['iddia'].strip(), 'alinti': alinti, 'baglam': x.get('baglam', '')})

        dogru = hakem(model, adaylar) if adaylar else []
        detay = (f"{len(dogru)} onayli, {kod_elenen} kod, "
                 f"{len(adaylar) - len(dogru)} hakem, {bulunamadi} bulunamadi")
        if len(dogru) < args.en_az:
            ozet['yetersiz'] += 1
            if not test:
                isaret.write_text('yetersiz', encoding='utf-8')
            print(f"[YETERSIZ] {veri['baslik'][:50]} ({detay})")
            continue
        hedef.write_text(not_yaz(veri, dogru), encoding='utf-8')
        ozet['yazildi'] += 1
        print(f"[NOT]      {veri['baslik'][:50]} ({detay})")

    print(f"\nOZET: {ozet['yazildi']} not yazildi, {ozet['yetersiz']} yetersiz, {ozet['atlandi']} atlandi")


if __name__ == '__main__':
    main()