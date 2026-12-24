from pathlib import Path

p = Path('ham_alinti.py')
s = p.read_text(encoding='utf-8')

YENI_TANIM = r'''ISARET = re.compile(r"\b(this|these|that|those|such|the previous|the next|the above|the following|the new|the same)\s+([\w-]+\s+){0,2}(argument|parameter|class|distribution|size|migration|structure|value|section|step|option|feature|field|function|method|attribute|property|behavior|setting|flag|mode|type|object|example|policy|plugin|gate)s?\b", re.I)
BASLA_FIIL = re.compile(r"^(Enables|Allows|Supports|Makes|Adds|Controls|Provides|Specifies|Determines|Defines|Sets|Uses|Causes|Prevents|Lets|Gets|Indicates|Represents|Contains|Holds|Used|Added)\b")
DIPNOT = re.compile(r"\[\d+\]|\(see\s|^For (example|instance)\b|^e\.g\.|^Such as\b")
ETIKET = ('''

adimlar = [
    (r'''re.split(r'(?<=[.!?])\s+(?=[A-Z0-9])', satir)''',
     r'''re.split(r'(?<=[.!?])\s+(?=[A-Z0-9`]|st\.)', satir)'''),
    ("ETIKET = (", YENI_TANIM),
    ("if GURULTU.search(c) or GURULTU2.search(c) or BAGLAMSIZ.search(c) or kod_gibi(c):",
     "if GURULTU.search(c) or GURULTU2.search(c) or BAGLAMSIZ.search(c) or ISARET.search(c) or BASLA_FIIL.search(c) or DIPNOT.search(c) or kod_gibi(c):"),
]

if 'ISARET' in s:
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
        p.with_suffix('.yedek2').write_text(s, encoding='utf-8')
        p.write_text(yeni, encoding='utf-8')
        print('Yama uygulandi. Yedek: ham_alinti.yedek2')