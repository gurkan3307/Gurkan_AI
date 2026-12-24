from pathlib import Path

p = Path('not_uret.py')
s = p.read_text(encoding='utf-8')

m1 = r'''def ingilizce_mi(t):'''
n1 = r'''ETIKET = ('Warning', 'Note', 'Tip', 'Important', 'Example', 'Caution', 'Info', 'Deprecated')
BAGLAMSIZ = re.compile(r'\b(example below|following example|above|below|as shown|shown here)\b', re.I)


def ingilizce_mi(t):'''

m2 = r'''        for c in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9])', blok):
            c = c.strip()
            kelimeler = c.split()
'''
n2 = r'''        blok = blok.replace('i.e.', 'i\u00b7e\u00b7').replace('e.g.', 'e\u00b7g\u00b7')
        for c in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9])', blok):
            c = c.strip().replace('i\u00b7e\u00b7', 'i.e.').replace('e\u00b7g\u00b7', 'e.g.')
            for et in ETIKET:
                if c.startswith(et + ' '):
                    c = c[len(et) + 1:]
                    break
            if BAGLAMSIZ.search(c):
                continue
            kelimeler = c.split()
'''

m3 = r'''        iddia, alinti = x['iddia'].strip(), adaylar[no - 1]['c']
'''
n3 = r'''        iddia = re.sub(r'^\s*\[[^\]]{0,80}\]\s*', '', x['iddia']).strip()
        alinti = adaylar[no - 1]['c']
'''

m4 = r'''    govde = '\n'.join(f"- {d['iddia']}\n  > {d['alinti']}" for d in dogrulananlar)'''
n4 = r'''    govde = '\n'.join(
        f"- {'**' + d['baglam'] + ':** ' if d.get('baglam') else ''}{d['iddia']}\n  > {d['alinti']}"
        for d in dogrulananlar)'''

m5 = "'varsayilan' ile 'zorunlu' ayni sey degildir. "
n5 = (m5 + "Alintidaki KOSULU dusuren iddia da false: 'dolu bir cache'e yeni giris eklenirse' "
      "ile 'yeni giris eklenirse' ayni sey degildir. ")

m6 = "Baglam varsa iddiada belirt. "
n6 = ("Baglam etiketini iddiaya kopyalama; gerekirse baglami cumlenin icinde ifade et. "
      "Cumledeki KOSULLARI (dolu, bos, yalnizca ... ise) iddiada koru. ")

adimlar = [(m1, n1), (m2, n2), (m3, n3), (m4, n4), (m5, n5), (m6, n6)]

if 'BAGLAMSIZ' in s:
    print('Zaten yamali.')
elif any(s.count(m) != 1 for m, _ in adimlar):
    for i, (m, _) in enumerate(adimlar, 1):
        print(f'  adim {i}: {s.count(m)} eslesme')
    print('Beklenen yapi bulunamadi, dosyaya dokunulmadi.')
else:
    yeni = s
    for m, n in adimlar:
        yeni = yeni.replace(m, n)
    try:
        compile(yeni, 'not_uret.py', 'exec')
    except SyntaxError as e:
        print('Derleme hatasi, dosyaya dokunulmadi:', e)
    else:
        p.with_suffix('.yedek4').write_text(s, encoding='utf-8')
        p.write_text(yeni, encoding='utf-8')
        print('Yama uygulandi. Yedek: not_uret.yedek4')