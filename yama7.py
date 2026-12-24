from pathlib import Path

p = Path('not_uret.py')
s = p.read_text(encoding='utf-8')

YENI = r'''INGILIZCE = {'the', 'is', 'are', 'of', 'to', 'and', 'for', 'in', 'be', 'will',
             'that', 'this', 'with', 'it', 'as', 'by', 'or', 'not', 'if'}
BASLANGIC_YASAK = {'this', 'these', 'it', 'they', 'that', 'those', 'so', 'however',
                   'but', 'and', 'also', 'then', 'such', 'note', 'see', 'here', 'there'}
MUTLAK = ('kesinlikle', 'asla', 'hiçbir', 'hicbir', 'her zaman', 'sadece', 'yalnızca',
          'yalnizca', 'mutlaka', 'daima')
MUTLAK_KANIT = ('always', 'never', 'only', 'must', 'exactly', 'solely', 'none',
                'every', 'nothing', 'no ')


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
        "En fazla 3 tanesini sec: somut bilgi iceren (deger, kural, davranis, kisit) cumleleri. "
        "Giris, gezinme, ayni seyi tekrar eden ya da icerigi olmayan cumleleri secme.\n"
        "Her secim icin 'iddia' yaz: TURKCE, tek cumle, cumlenin soyledigini ozetle. "
        "Baglam varsa iddiada belirt. "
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
        iddia, alinti = x['iddia'].strip(), adaylar[no - 1]['c']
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
            "'varsayilan' ile 'zorunlu' ayni sey degildir. Iddiada 'kesinlikle, asla, her zaman, "
            "sadece' gibi mutlak bir ifade var ama alintida yoksa false de.\n"
            'Sadece JSON dondur: {"sonuc":[{"no":1,"destekliyor":true,"neden":"kisa"}]}\n\n'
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
'''

m1 = "adaylar.append({'iddia': x['iddia'].strip(), 'alinti': alinti})"
n1 = "adaylar.append({'iddia': x['iddia'].strip(), 'alinti': alinti, 'baglam': x.get('baglam', '')})"
m2 = r"'kontrol: alinti_kaynakta_var + model_hakem_onayli\n'"
n2 = r"'kontrol: alinti_kaynakta_var + model_hakem_onayli\nyontem: v3\n'"
m3 = "        veri = json.loads(dosya.read_text(encoding='utf-8'))\n"
n3 = m3 + "        veri['baslik'] = veri['baslik'].replace('\\u00b6', '').strip()\n"

a = s.find('INGILIZCE = {')
b = s.find('def dosya_adi(')

if 'MUTLAK_KANIT' in s:
    print('Zaten yamali.')
elif a < 0 or b < a or s.count(m1) != 1 or s.count(m2) != 1 or s.count(m3) != 1:
    print('Beklenen yapi bulunamadi, dosyaya dokunulmadi.')
else:
    yeni = (s[:a] + YENI + '\n\n' + s[b:]).replace(m1, n1).replace(m2, n2).replace(m3, n3)
    try:
        compile(yeni, 'not_uret.py', 'exec')
    except SyntaxError as e:
        print('Derleme hatasi, dosyaya dokunulmadi:', e)
    else:
        p.with_suffix('.yedek3').write_text(s, encoding='utf-8')
        p.write_text(yeni, encoding='utf-8')
        print('Yama uygulandi. Yedek: not_uret.yedek3')