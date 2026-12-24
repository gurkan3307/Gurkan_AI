import random
from pathlib import Path

HAM = Path(r'D:\GURKANUS27 Yapay Zeka\GURKAN_AI_Bilgi_Bankasi\10b - Ham Alintilar')
N = 40
satirlar = []
for p in HAM.glob('*.md'):
    for l in p.read_text(encoding='utf-8', errors='replace').splitlines():
        if l.startswith('- '):
            satirlar.append((p.name[:45], l[2:]))
secim = random.sample(satirlar, min(N, len(satirlar)))
cikti = [f'Toplam cumle: {len(satirlar)}, ornek: {len(secim)}\n']
for n, (ad, c) in enumerate(secim, 1):
    cikti.append(f'{n}. [{ad}] {c}')
Path('ham_ornek.txt').write_text('\n'.join(cikti), encoding='utf-8')
print(f'{len(satirlar)} cumle, {len(secim)} ornek ham_ornek.txt dosyasina yazildi.')