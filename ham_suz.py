"""Ham alinti suzgeci v2 (yerel model hakem). Varsayilan: onizleme.
--apply: once _arsiv_ham_suzme_oncesi klasorune yedekler, sonra notlari yeniden yazar."""
import argparse
import random
import re
import shutil
import time
from pathlib import Path

from not_uret import json_al, sohbet

VAULT = Path(r'D:\GURKANUS27 Yapay Zeka\GURKAN_AI_Bilgi_Bankasi')
HAM = VAULT / '10b - Ham Alintilar'
YEDEK = Path(__file__).resolve().parent / '_arsiv_ham_suzme_oncesi'
GRUP = 15


def maddeler(metin):
    sonuc = []
    for l in metin.splitlines():
        if not l.startswith('- '):
            continue
        m = re.match(r'^- \*\*(.+?)\*\* \u2014 (.+)$', l)
        sonuc.append((m.group(1), m.group(2)) if m else ('', l[2:]))
    return sonuc


def sinifla(model, grup):
    satirlar = '\n'.join(f"{n}. " + (f"[{c}] >> " if c else '') + s
                         for n, (c, s) in enumerate(grup, 1))
    istek = (
        "/no_think\n"
        "Below are numbered sentences from technical documentation. A part in [brackets] before '>>' "
        "is the heading the sentence appeared under; it may be wrong or truncated.\n"
        "KEEP a sentence only if ALL are true:\n"
        "1. It is fully understandable on its own: no unresolved reference such as 'this', 'that', 'it', "
        "'then', 'the previous step', 'the example'.\n"
        "2. It states a concrete technical fact: a rule, behavior, default value, constraint, "
        "requirement or error condition.\n"
        "3. It is NOT tutorial narration, general advice, a joke, marketing, an introduction, "
        "a release note or changelog entry, or a detail of one specific demo.\n"
        "4. It is a complete sentence, not a fragment.\n"
        "If unsure, drop it.\n"
        "For kept sentences whose [heading] is unrelated, truncated, or a command or garbage, "
        "also list their number in \"bad_heading\".\n"
        'Return only JSON: {"keep":[numbers],"bad_heading":[numbers]}\n\n' + satirlar
    )
    veri = json_al(sohbet(model, istek, 200))
    keep = veri.get('keep')
    if not isinstance(keep, list):
        return None
    bad = veri.get('bad_heading')
    bad = bad if isinstance(bad, list) else []

    def sayilar(l):
        s = set()
        for x in l:
            try:
                s.add(int(x))
            except (TypeError, ValueError):
                pass
        return s
    k = sayilar(keep)
    return k, sayilar(bad) & k


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='qwen/qwen3-8b')
    ap.add_argument('--en-fazla', type=int, default=0, help='kac not islensin (0 = hepsi)')
    ap.add_argument('--en-az', type=int, default=3)
    ap.add_argument('--apply', action='store_true')
    args = ap.parse_args()

    bekleyen = [p for p in sorted(HAM.glob('*.md'))
                if 'model_suzgec_onayli' not in p.read_text(encoding='utf-8', errors='replace')]
    toplam_bekleyen = len(bekleyen)
    if args.en_fazla:
        bekleyen = (bekleyen[:args.en_fazla] if args.apply
                    else random.sample(bekleyen, min(args.en_fazla, len(bekleyen))))

    t0 = time.time()
    islenen = toplam = kalan = elenen_not = hata = temizlenen = 0
    kabul, ret, baslik_ornek = [], [], []
    for i, p in enumerate(bekleyen, 1):
        metin = p.read_text(encoding='utf-8', errors='replace')
        mad = maddeler(metin)
        if not mad:
            continue
        secilen, bad, basarili = set(), set(), True
        for g in range(0, len(mad), GRUP):
            grup = mad[g:g + GRUP]
            try:
                sonuc = sinifla(args.model, grup)
            except Exception as e:
                print(f'   model hatasi: {e}')
                sonuc = None
            if sonuc is None:
                basarili = False
                break
            k, b = sonuc
            secilen |= {g + n - 1 for n in k if 1 <= n <= len(grup)}
            bad |= {g + n - 1 for n in b if 1 <= n <= len(grup) and grup[n - 1][0]}
        if not basarili:
            hata += 1
            continue
        islenen += 1
        toplam += len(mad)
        kalan += len(secilen)
        temizlenen += len(bad & secilen)
        for j, (c, s) in enumerate(mad):
            if j in secilen:
                (baslik_ornek if j in bad else kabul).append((p.name[:28], c, s))
            else:
                ret.append((p.name[:28], c, s))

        if args.apply:
            YEDEK.mkdir(exist_ok=True)
            shutil.copy2(p, YEDEK / p.name)
            if len(secilen) < args.en_az:
                p.unlink()
                elenen_not += 1
            else:
                yeni, j = [], -1
                for l in metin.splitlines():
                    if l.startswith('- '):
                        j += 1
                        if j not in secilen:
                            continue
                        if j in bad:
                            l = '- ' + mad[j][1]
                    yeni.append(l)
                t = '\n'.join(yeni) + '\n'
                t = re.sub(r'alinti_sayisi: \d+', f'alinti_sayisi: {len(secilen)}', t, count=1)
                t = t.replace('kontrol: alinti_kaynakta_var\n',
                              'kontrol: alinti_kaynakta_var + model_suzgec_onayli\n', 1)
                t = t.replace('yontem: ham_v2\n', 'yontem: ham_v2s\n', 1)
                p.write_text(t, encoding='utf-8')
        if i % 25 == 0:
            print(f'  {i}/{len(bekleyen)} not islendi...')

    gecen = time.time() - t0
    if not args.apply:
        for etiket, liste in (('KABUL', kabul), ('BASLIGI TEMIZLENEN', baslik_ornek), ('RED', ret)):
            print(f'\n--- {etiket} ornekleri ---')
            for ad, c, s in random.sample(liste, min(8, len(liste))):
                print(f'  [{ad}] {c or "-"} >> {s[:140]}')
    print(f'\nOZET: {islenen} not, {toplam} cumle, {kalan} kabul (%{kalan / max(toplam, 1) * 100:.0f}), '
          f'{temizlenen} basligi temizlendi, {hata} hatali, {elenen_not} not elendi, sure {gecen:.0f} sn')
    if islenen:
        print(f'Tum {toplam_bekleyen} not icin tahmini sure: ~{gecen / islenen * toplam_bekleyen / 3600:.1f} saat')
    print('Yazildi.' if args.apply else 'ONIZLEME: hicbir sey yazilmadi. Yazmak icin --apply ekle.')


if __name__ == '__main__':
    main()