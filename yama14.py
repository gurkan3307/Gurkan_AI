from pathlib import Path

p = Path('ham_alinti.py')
s = p.read_text(encoding='utf-8')

YENI = r'''def baglam_mi(satir):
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


'''
a = s.find('def baglam_mi(satir):')
b = s.find('def cumleler(metin):')
if "rstrip('#')" in s:
    print('Zaten yamali.')
elif a < 0 or b < a:
    print('baglam_mi bulunamadi, dosyaya dokunulmadi.')
else:
    yeni = s[:a] + YENI + s[b:]
    try:
        compile(yeni, 'ham_alinti.py', 'exec')
    except SyntaxError as e:
        print('Derleme hatasi, dosyaya dokunulmadi:', e)
    else:
        p.with_suffix('.yedek3').write_text(s, encoding='utf-8')
        p.write_text(yeni, encoding='utf-8')
        print('Yama uygulandi. Yedek: ham_alinti.yedek3')