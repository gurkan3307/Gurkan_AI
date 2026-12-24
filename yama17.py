from pathlib import Path

p = Path('ham_alinti.py')
s = p.read_text(encoding='utf-8')

adimlar = [
    ("def norm(s):\n",
     "SAYFA_ATLA = re.compile(r\"release notes|release-notes|/releases?/|changelog|\\bfaq\\b|frequently asked\", re.I)\n\n\ndef norm(s):\n"),
    ("    ilk = b.split()[0].lower().strip(',')\n",
     "    if ':' in b or '/' in b or re.fullmatch(r'[a-z]+', b):\n        return ''\n    ilk = b.split()[0].lower().strip(',')\n"),
    (r"        veri['baslik'] = veri['baslik'].replace('\u00b6', '').strip()" + "\n",
     r"        veri['baslik'] = veri['baslik'].replace('\u00b6', '').strip()" + "\n"
     "        if SAYFA_ATLA.search(veri['baslik'] + ' ' + veri['url']):\n"
     "            yetersiz += 1\n"
     "            continue\n"),
]

if 'SAYFA_ATLA' in s:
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
        compile(yeni, 'ham_alinti.py', 'exec')
    except SyntaxError as e:
        print('Derleme hatasi, dosyaya dokunulmadi:', e)
    else:
        p.with_suffix('.yedek6').write_text(s, encoding='utf-8')
        p.write_text(yeni, encoding='utf-8')
        print('Yama uygulandi. Yedek: ham_alinti.yedek6')