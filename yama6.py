from pathlib import Path

p = Path('not_uret.py')
s = p.read_text(encoding='utf-8')

YENI = r'''INGILIZCE = {'the', 'is', 'are', 'of', 'to', 'and', 'for', 'in', 'be', 'will',
             'that', 'this', 'with', 'it', 'as', 'by', 'or', 'not', 'if'}
BASLANGIC_YASAK = {'this', 'these', 'it', 'they', 'that', 'those', 'so', 'however',
                   'but', 'and', 'also', 'then', 'such', 'note', 'see', 'here', 'there'}


def ingilizce_mi(t):
    kelimeler = re.findall(r"[a-z']+", t.lower())
    return sum(k in INGILIZCE for k in kelimeler) >= 2


def cumleler(parca):
    metin = re.sub(r'\s+', ' ', parca)
    metin = metin.replace('|', ' ||| ').replace('\u00b6', ' ||| ')
    metin = re.sub(r'\s[-\u2013]\s(?=[A-Za-z_`])', ' ||| ', metin)
    adaylar = []
    for blok in metin.split('|||'):
        for c in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9])', blok):
            c = c.strip()
            kelimeler = c.split()
            if not 10 <= len(kelimeler) <= 40 or len(c) < MIN_ALINTI:
                continue
            if not (c[0].isupper() or c[0].isdigit()) or c[-1] not in '.!?':
                continue
            if kelimeler[0].lower().strip(',') in BASLANGIC_YASAK:
                continue
            if any(x in c for x in ('>>>', 'Traceback', '...', '\u2026')) or kod_gibi(c):
                continue
            adaylar.append(c)
    if len(adaylar) > 14:
        adaylar = [adaylar[int(i * len(adaylar) / 14)] for i in range(14)]
    return adaylar


def sor(model, parca):
    adaylar = cumleler(parca)
    if len(adaylar) < 3:
        return []
    liste = '\n'.join(f'{n}. {c}' for n, c in enumerate(adaylar, 1))
    istek = (
        "/no_think\n"
        "Asagida bir dokumantasyondan numarali Ingilizce cumleler var. En fazla 3 tanesini sec: "
        "somut bilgi iceren (deger, kural, davranis, kisit) cumleleri. "
        "Giris, gezinme, ayni seyi tekrar eden ya da icerigi olmayan cumleleri secme.\n"
        "Her secim icin 'iddia' yaz: TURKCE, tek cumle, secilen cumlenin soyledigi seyi ozetle. "
        "Ingilizce cumleyi kopyalama. Sadece kod, fonksiyon ve parametre adlari Ingilizce kalabilir. "
        "Cumlede olmayan hicbir ayrinti ekleme.\n"
        'Sadece JSON dondur: {"secimler":[{"no":1,"iddia":"Turkce ozet cumlesi"}]}\n\n' + liste
    )
    secimler = json_al(sohbet(model, istek, 500)).get('secimler')
    if not isinstance(secimler, list):
        return []
    sonuc = []
    for x in secimler:
        if not isinstance(x, dict) or not isinstance(x.get('iddia'), str):
            continue
        if ingilizce_mi(x['iddia']):
            continue
        try:
            no = int(x.get('no'))
        except (TypeError, ValueError):
            continue
        if 1 <= no <= len(adaylar):
            sonuc.append({'iddia': x['iddia'], 'alinti': adaylar[no - 1]})
    return sonuc
'''

a = s.find('def cumleler(parca):')
b = s.find('def hakem(model, ciftler):')
if 'def ingilizce_mi(' in s:
    print('Zaten yamali.')
elif a < 0 or b < a:
    print('cumleler/sor bulunamadi, dosyaya dokunulmadi.')
else:
    p.with_suffix('.yedek2').write_text(s, encoding='utf-8')
    p.write_text(s[:a] + YENI + '\n\n' + s[b:], encoding='utf-8')
    print('Yama uygulandi. Yedek: not_uret.yedek2')