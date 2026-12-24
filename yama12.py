from pathlib import Path

p = Path('ham_alinti.py')
s = p.read_text(encoding='utf-8')

m1 = "ETIKET = ("
n1 = r'''GURULTU2 = re.compile(r"\b(in this (example|tutorial|section|page|guide|document|chapter)|you will (learn|run|create|see|need)|we will|we'll|let's)\b|[;,]\s*see\s+[A-Z]", re.I)
ETIKET = ('''
m2 = "if GURULTU.search(c) or BAGLAMSIZ.search(c) or kod_gibi(c):"
n2 = "if GURULTU.search(c) or GURULTU2.search(c) or BAGLAMSIZ.search(c) or kod_gibi(c):"

if 'GURULTU2' in s:
    print('Zaten yamali.')
elif s.count(m1) != 1 or s.count(m2) != 1:
    print('Beklenen yapi bulunamadi, dosyaya dokunulmadi.')
else:
    yeni = s.replace(m1, n1).replace(m2, n2)
    try:
        compile(yeni, 'ham_alinti.py', 'exec')
    except SyntaxError as e:
        print('Derleme hatasi, dosyaya dokunulmadi:', e)
    else:
        p.with_suffix('.yedek').write_text(s, encoding='utf-8')
        p.write_text(yeni, encoding='utf-8')
        print('Yama uygulandi.')