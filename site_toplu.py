from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

import kaynak_cek
from url_topla import oku, sitemap_bul

dosya = Path(__file__).resolve().parent / 'adaylar.txt'
for satir in dosya.read_text(encoding='utf-8').splitlines():
    kok = satir.strip().rstrip('/')
    if not kok.startswith('http'):
        continue
    print(f'\n{kok}')
    urller = []
    try:
        for sm in sitemap_bul(kok):
            urller += oku(sm)
    except Exception as e:
        print(f'   hata: {e}')
        continue
    urller = list(dict.fromkeys(urller))
    if not urller:
        print('   sitemap bos ya da yok')
        continue
    izin = kaynak_cek.izinli(urller[0])
    sayac = Counter('/' + '/'.join([x for x in urlparse(u).path.split('/') if x][:2]) for u in urller)
    print(f"   {len(urller)} URL, robots izni: {'EVET' if izin else 'HAYIR'}")
    for yol, n in sayac.most_common(4):
        print(f'      {n:6}  {yol}')