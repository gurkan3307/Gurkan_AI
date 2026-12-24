from pathlib import Path

p = Path('not_uret.py')
s = p.read_text(encoding='utf-8')
a1 = "        if hedef.exists():\n"
b1 = "        isaret = dosya.with_suffix('.islendi')\n        if hedef.exists() or isaret.exists():\n"
a2 = "            ozet['yetersiz'] += 1\n"
b2 = "            ozet['yetersiz'] += 1\n            isaret.write_text('yetersiz', encoding='utf-8')\n"

if 'isaret' in s:
    print('Zaten yamali.')
elif s.count(a1) == 1 and s.count(a2) == 1:
    p.write_text(s.replace(a1, b1).replace(a2, b2), encoding='utf-8')
    print('Yama uygulandi.')
else:
    print('Beklenen satirlar bulunamadi, dosyaya dokunulmadi.')