from pathlib import Path

p = Path('ham_alinti.py')
s = p.read_text(encoding='utf-8')

YENI = r'''GURULTU3 = re.compile(r"^(We|Now|Next|Finally|Lastly|Notice|First|Then)\b|\byou (now )?have \d+\b|"
                      r"\bthe following\b|\bauditing event\b|\bwe(’|')ve\b", re.I)
ADLI = re.compile(r"^@?[A-Za-z_][\w.]*(\([\w=, *.]*\))?$")
TITLE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 :'’/.\-]{2,70}$")


def baglam_mi(satir):
    s = re.sub(r'^[-*\u2022#]+\s*', '', satir.replace('\u00b6', '')).strip().rstrip('#').strip()
    if not 3 <= len(s) <= 80 or len(s.split()) > 9:
        return ''
    if s[-1] in '.!?;:,' or s.lower() in BASLIK_YASAK:
        return ''
    if re.search(r'[{};<>$=\\]', s) or ' -- ' in s or s.count('(') != s.count(')'):
        return ''
    if s[0].islower() and len(s.split()) > 3:
        return ''
    return s


def baglam_gecerli(b):
    if not b:
        return ''
    if ADLI.match(b):
        return b
    if TITLE.match(b):
        k = b.split()
        if len(k) >= 3 and all(w.isupper() for w in k if w.isalpha()):
            return ''
        return b
    return ''


def cumleler(metin):
    sonuc = []
    baglam = ''
    for satir in metin.split('\n'):
        satir = satir.strip()
        if not satir or '|' in satir:
            continue
        b = baglam_mi(satir)
        if b:
            baglam = b
            continue
        satir = re.sub(r'^[-*\u2022]\s+', '', satir.replace('\u00b6', ' ')).strip()
        satir = satir.replace('i.e.', 'i\u00b7e\u00b7').replace('e.g.', 'e\u00b7g\u00b7')
        for c in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9`]|st\.)', satir):
            c = c.strip().replace('i\u00b7e\u00b7', 'i.e.').replace('e\u00b7g\u00b7', 'e.g.')
            for et in ETIKET:
                if c.startswith(et + ' '):
                    c = c[len(et) + 1:]
                    break
            k = c.split()
            if not 8 <= len(k) <= 40 or len(c) < 50:
                continue
            if not (c[0].isupper() or c[0].isdigit()) or c[-1] not in '.!?':
                continue
            if k[0].lower().strip(',') in YASAK_BASLANGIC:
                continue
            if (GURULTU.search(c) or GURULTU2.search(c) or GURULTU3.search(c) or BAGLAMSIZ.search(c)
                    or ISARET.search(c) or DIPNOT.search(c) or KALIP.search(c) or ZAMIR.search(c)
                    or kod_gibi(c)):
                continue
            bg = baglam_gecerli(baglam)
            if BASLA_FIIL.search(c) and not bg:
                continue
            if puan(c) >= 2 and (SINYAL.search(c) or KOD.search(c)):
                sonuc.append((bg, c))
    return sonuc


'''

a = s.find('def baglam_mi(satir):')
b = s.find('def mevcut_alintilar():')
if 'GURULTU3' in s:
    print('Zaten yamali.')
elif a < 0 or b < a:
    print('Beklenen yapi bulunamadi, dosyaya dokunulmadi.')
else:
    yeni = s[:a] + YENI + s[b:]
    try:
        compile(yeni, 'ham_alinti.py', 'exec')
    except SyntaxError as e:
        print('Derleme hatasi, dosyaya dokunulmadi:', e)
    else:
        p.with_suffix('.yedek4').write_text(s, encoding='utf-8')
        p.write_text(yeni, encoding='utf-8')
        print('Yama uygulandi. Yedek: ham_alinti.yedek4')