from pathlib import Path

p = Path('not_uret.py')
s = p.read_text(encoding='utf-8')
a = r'''"Metinde olmayan hicbir sey yazma. Sadece su JSON'u dondur:\n"'''
b = r'''"Iddia somut olsun: bir deger, davranis, kural ya da ad icersin. Icerigi olmayan cumle yazma (ornek: 'ayar var', 'verilmistir'). Teknik terimleri Ingilizce birak, Turkceye cevirme.\n"
        ''' + a

if 'Iddia somut olsun' in s:
    print('Zaten yamali.')
elif s.count(a) == 1:
    p.write_text(s.replace(a, b), encoding='utf-8')
    print('Yama uygulandi.')
else:
    print('Beklenen satir bulunamadi, dosyaya dokunulmadi.')