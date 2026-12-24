from pathlib import Path

p = Path('not_uret.py')
s = p.read_text(encoding='utf-8')

m_c = ("        for parca in sec(parcala(veri['metin']), args.max_parca):\n"
       "            try:\n"
       "                gelenler = sor(model, parca)\n"
       "            except Exception as e:\n"
       "                print(f'   model hatasi: {e}')\n"
       "                continue\n")
n_c = r'''        parcalar = sec(parcala(veri['metin']), args.max_parca)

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
'''

adimlar = [
    ("import argparse\n", "import argparse\nfrom concurrent.futures import ThreadPoolExecutor\n"),
    ("    ap.add_argument('--en-az', type=int, default=3)\n",
     "    ap.add_argument('--en-az', type=int, default=3)\n    ap.add_argument('--paralel', type=int, default=1)\n"),
    (m_c, n_c),
    (',"neden":"kisa"', ''),
    ("En fazla 3 tanesini sec", "En fazla 4 tanesini sec"),
]

if 'ThreadPoolExecutor' in s:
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
        p.with_suffix('.yedek5').write_text(s, encoding='utf-8')
        p.write_text(yeni, encoding='utf-8')
        print('Yama uygulandi. Yedek: not_uret.yedek5')