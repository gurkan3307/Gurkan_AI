from pathlib import Path

p = Path('not_uret.py')
s = p.read_text(encoding='utf-8')

YENI = r'''def cumleler(parca):
    metin = re.sub(r'\s+', ' ', parca)
    sonuc = []
    for c in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9])', metin):
        c = c.strip()
        if 10 <= len(c.split()) <= 40 and len(c) >= MIN_ALINTI and not kod_gibi(c):
            sonuc.append(c)
    if len(sonuc) > 14:
        sonuc = [sonuc[int(i * len(sonuc) / 14)] for i in range(14)]
    return sonuc


def sor(model, parca):
    adaylar = cumleler(parca)
    if len(adaylar) < 3:
        return []
    liste = '\n'.join(f'{n}. {c}' for n, c in enumerate(adaylar, 1))
    istek = (
        "/no_think\n"
        "Asagida bir dokumantasyondan numarali cumleler var. En fazla 3 tanesini sec: "
        "somut bilgi iceren (deger, kural, davranis, kisit) cumleleri. "
        "Giris, gezinme ya da icerigi olmayan cumleleri secme.\n"
        "Her secim icin Turkce, tek cumlelik 'iddia' yaz: secilen cumlenin soyledigi seyi ozetle, "
        "cumlede olmayan hicbir ayrinti ekleme. Teknik terimleri Ingilizce birak.\n"
        'Sadece JSON dondur: {"secimler":[{"no":1,"iddia":"..."}]}\n\n' + liste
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
        if 1 <= no <= len(adaylar):
            sonuc.append({'iddia': x['iddia'], 'alinti': adaylar[no - 1]})
    return sonuc
'''

a = s.find('def sor(model, parca):')
b = s.find('def hakem(model, ciftler):')
if 'def cumleler(' in s:
    print('Zaten yamali.')
elif a < 0 or b < a:
    print('sor fonksiyonu bulunamadi, dosyaya dokunulmadi.')
else:
    p.with_suffix('.yedek').write_text(s, encoding='utf-8')
    p.write_text(s[:a] + YENI + '\n\n' + s[b:], encoding='utf-8')
    print('Yama uygulandi. Yedek: not_uret.yedek')