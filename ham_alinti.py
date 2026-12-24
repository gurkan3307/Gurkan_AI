"""Ham alinti hatti v2 (modelsiz): ham_kaynaklar/ -> en bilgi dolu cumleler + baslik baglami -> vault/10b.
Varsayilan: onizleme. --apply ile yazar, asla uzerine yazmaz."""
import argparse
import json
import random
import re
from pathlib import Path
from urllib.parse import urlparse

KLASOR = Path(__file__).resolve().parent
HAM = KLASOR / 'ham_kaynaklar'
VAULT = Path(r'D:\GURKANUS27 Yapay Zeka\GURKAN_AI_Bilgi_Bankasi')
KAYNAKLI = VAULT / '10 - Kaynak Kontrollu Bilgiler'
HEDEF = VAULT / '10b - Ham Alintilar'

SINYAL = re.compile(r"\b(must|should|cannot|can't|won't|will|returns?|raises?|defaults?|only|always|"
                    r"never|if|when|unless|requires?|supports?|ignored|allowed|not)\b", re.I)
KOD = re.compile(r'[A-Za-z]+_[A-Za-z_]+|\w+\(\)|`[^`]+`|\b\d+\b')
GURULTU = re.compile(r'\b(click|see also|see the|learn more|for more (information|details)|'
                     r'new in version|changed in version|added in version|deprecated since|'
                     r'copyright|license)\b', re.I)
GURULTU2 = re.compile(r"\b(in this (example|tutorial|section|page|guide|document|chapter)|"
                      r"you will (learn|run|create|see|need)|we will|we'll|let's)\b|[;,]\s*see\s+[A-Z]", re.I)
ISARET = re.compile(r"\b(this|these|that|those|such|the previous|the next|the above|the following|"
                    r"the new|the same)\s+([\w-]+\s+){0,2}(argument|parameter|class|distribution|size|"
                    r"migration|structure|value|section|step|option|feature|field|function|method|"
                    r"attribute|property|behavior|setting|flag|mode|type|object|example|policy|plugin|gate)s?\b",
                    re.I)
KALIP = re.compile(r"server must be at or later than version|you need to have a kubernetes cluster|"
                   r"must be configured to communicate with your cluster|make sure (that )?you have|"
                   r"before you begin", re.I)
ZAMIR = re.compile(r"\b(this|these|those)\s+(is|are|means|will|may|can|should|must|does|do|has|have|"
                   r"allows|to)\b|\b(for|of|on|by|with)\s+this\s+to\b", re.I)
BASLA_FIIL = re.compile(r"^(Enables|Allows|Supports|Makes|Adds|Controls|Provides|Specifies|Determines|"
                        r"Defines|Sets|Uses|Causes|Prevents|Lets|Gets|Indicates|Represents|Contains|"
                        r"Holds|Used|Added|Returns?|Raises?|Raised|Called|Executed|Hook)\b")
DIPNOT = re.compile(r"\[\d+\]|\(see\s|^For (example|instance)\b|^e\.g\.|^Such as\b")
YASAK_BASLANGIC = {'this', 'these', 'it', 'they', 'that', 'those', 'so', 'however', 'but',
                   'and', 'also', 'then', 'such', 'note', 'see', 'here', 'there'}
ETIKET = ('Warning', 'Note', 'Tip', 'Important', 'Example', 'Caution', 'Info', 'Deprecated')
BAGLAMSIZ = re.compile(r'\b(example below|following example|above|below|as shown|shown here)\b', re.I)
BASLIK_YASAK = {'parameters', 'returns', 'example', 'examples', 'see also', 'note', 'notes', 'warning',
                'changed', 'new', 'deprecated', 'contents', 'table of contents', 'navigation',
                'previous', 'next'}


SAYFA_ATLA = re.compile(r"release notes|release-notes|/releases?/|changelog|\bfaq\b|frequently asked", re.I)


def norm(s):
    s = s.replace('\u2019', "'").replace('\u2018', "'").replace('\u201c', '"').replace('\u201d', '"')
    return re.sub(r'\s+', ' ', s).strip().lower()


def kod_gibi(a):
    if any(x in a for x in ('#', '>>>', '...', '\u2026', '{', '}', '|')):
        return True
    if a[:1] in '\'"`@$<' and a[-1:] in '\'"`':
        return True
    if re.search(r'\bdef \w+\(|^\s*(from \S+ )?import \S+|^\s*return\b|=\s*\w+\(|@\w+\.\w+', a):
        return True
    iyi = sum(c.isalnum() or c in " ,.;:'-()_/`" for c in a)
    return iyi / max(len(a), 1) < 0.90


def puan(c):
    p = 0
    if SINYAL.search(c):
        p += 1
    if KOD.search(c):
        p += 1
    if 14 <= len(c.split()) <= 32:
        p += 1
    return p


GURULTU3 = re.compile(r"^(We|Now|Next|Finally|Lastly|Notice|First|Then)\b|\byou (now )?have \d+\b|"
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


YASAK_BASLANGIC |= {'therefore', 'thus', 'hence', 'otherwise', 'instead', 'additionally',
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
    if ':' in b or '/' in b or re.fullmatch(r'[a-z]+', b):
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


def mevcut_alintilar():
    s = set()
    if KAYNAKLI.is_dir():
        for p in KAYNAKLI.glob('*.md'):
            for l in p.read_text(encoding='utf-8', errors='replace').splitlines():
                if l.startswith('  > '):
                    s.add(norm(l[4:]))
    return s


def dosya_adi(baslik, url):
    t = (re.sub(r'[<>:"/\\|?*\n\r]', '', baslik).strip()[:60]) or 'adsiz'
    return f"{t} ({urlparse(url).netloc.replace('www.', '')}) [ham].md"


def not_yaz(veri, liste):
    url = veri['url']
    govde = '\n'.join(f'- **{b}** \u2014 {c}' if b else f'- {c}' for b, c in liste)
    return ('---\ndurum: ham_alinti\nkontrol: alinti_kaynakta_var\ndil: en\nyontem: ham_v2\n'
            'kaynak_turu: web_sayfasi\n'
            f'kaynak_url: "{url}"\ncekim_tarihi: {veri["cekim_tarihi"]}\n'
            f'kaynak_metin_sha256: {veri["metin_sha256"]}\nalinti_sayisi: {len(liste)}\n'
            'tags:\n  - gurkan-ai\n  - kaynak-kontrollu\n  - ham-alinti\n'
            f'kaynaklar:\n  - "{url}"\n---\n\n'
            f'# {veri["baslik"]}\n\n## Ham alintilar (Ingilizce, kaynaktan birebir)\n{govde}\n\n'
            f'## Kaynak\n{url}\n')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--max-sayfa', type=int, default=40)
    ap.add_argument('--en-az', type=int, default=3)
    args = ap.parse_args()

    gorulen = mevcut_alintilar()
    yazilan = alinti_toplam = yetersiz = atlandi = 0
    ornek = []
    for dosya in sorted(HAM.glob('*.json')):
        veri = json.loads(dosya.read_text(encoding='utf-8'))
        veri['baslik'] = veri['baslik'].replace('\u00b6', '').strip()
        if SAYFA_ATLA.search(veri['baslik'] + ' ' + veri['url']):
            yetersiz += 1
            continue
        hedef = HEDEF / dosya_adi(veri['baslik'], veri['url'])
        if hedef.exists():
            atlandi += 1
            continue
        liste, sayfa_gorulen = [], set()
        for b, c in cumleler(veri['metin']):
            n = norm(c)
            if n in gorulen or n in sayfa_gorulen:
                continue
            sayfa_gorulen.add(n)
            liste.append((b, c))
        if len(liste) > args.max_sayfa:
            liste = sorted(liste, key=lambda t: puan(t[1]), reverse=True)[:args.max_sayfa]
        if len(liste) < args.en_az:
            yetersiz += 1
            continue
        yazilan += 1
        alinti_toplam += len(liste)
        gorulen |= sayfa_gorulen
        b, c = random.choice(liste)
        ornek.append((veri['baslik'][:30], b, c))
        if args.apply:
            HEDEF.mkdir(parents=True, exist_ok=True)
            try:
                with hedef.open('x', encoding='utf-8') as f:
                    f.write(not_yaz(veri, liste))
            except FileExistsError:
                atlandi += 1

    for bs, b, c in random.sample(ornek, min(14, len(ornek))):
        print(f'  [{bs}] {b or "-"} >> {c[:130]}')
    print(f"\nOZET: {yazilan} not, {alinti_toplam} alinti, {yetersiz} yetersiz sayfa, {atlandi} atlandi")
    print('Yazildi.' if args.apply else 'ONIZLEME: hicbir sey yazilmadi. Gercek yazim icin --apply ekle.')


if __name__ == '__main__':
    main()