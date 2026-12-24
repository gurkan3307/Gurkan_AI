from pathlib import Path

p = Path('ham_alinti.py')
s = p.read_text(encoding='utf-8')

YENI = r'''YASAK_BASLANGIC |= {'therefore', 'thus', 'hence', 'otherwise', 'instead', 'additionally',
                    'furthermore', 'moreover', 'consequently', 'similarly', 'likewise',
                    'alternatively', 'meanwhile', 'still', 'yet', 'now', 'finally'}
BASLIK_ILK_YASAK = {'the', 'a', 'an', 'this', 'that', 'these', 'those', 'in', 'on', 'to', 'for',
                    'of', 'with', 'by', 'if', 'it', 'they', 'we', 'you', 'your', 'and', 'or', 'but'}
DEIKSIS = re.compile(r"\b(this|these|those)\s+[a-z][\w-]*|\bthat\s+(approach|mechanism|schema|way|case|"
                     r"process|setting|option|value|behavior|result|situation|method|function|feature)\b",
                     re.I)


def devamli(c):
    for m in re.finditer(r'\.\s+[a-z]', c):
        onceki = re.findall(r'(\w+)$', c[:m.start()])
        if onceki and onceki[0].lower() in ('etc', 'vs', 'approx', 'no', 'fig', 'eg', 'ie'):
            continue
        return True
    return False


def baglam_gecerli(b):
    if not b:
        return ''
    ilk = b.split()[0].lower().strip(',')
    if ilk in BASLIK_ILK_YASAK:
        return ''
    k = [w for w in b.split() if w.isalpha()]
    buyuk = [w for w in k if w.isupper() and len(w) > 1]
    if len(buyuk) >= 2 and len(buyuk) < len(k):
        return ''
    if ADLI.match(b):
        return b
    if TITLE.match(b):
        if len(k) >= 3 and all(w.isupper() for w in k):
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
                    or kod_gibi(c) or devamli(c)):
                continue
            bg = baglam_gecerli(baglam)
            if not bg and (BASLA_FIIL.search(c) or DEIKSIS.search(c)):
                continue
            if puan(c) >= 2 and (SINYAL.search(c) or KOD.search(c)):
                sonuc.append((bg, c))
    return sonuc


'''

a = s.find('def baglam_gecerli(b):')
b = s.find('def mevcut_alintilar():')
if 'DEIKSIS' in s:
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
        p.with_suffix('.yedek5').write_text(s, encoding='utf-8')
        p.write_text(yeni, encoding='utf-8')
        print('Yama uygulandi. Yedek: ham_alinti.yedek5')