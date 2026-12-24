import random
from pathlib import Path

VAULT = Path(r'D:\GURKANUS27 Yapay Zeka\GURKAN_AI_Bilgi_Bankasi')
KLASOR = VAULT / '10 - Kaynak Kontrollu Bilgiler'
N = 30

ciftler = []
for p in KLASOR.glob('*.md'):
    t = p.read_text(encoding='utf-8', errors='replace')
    if 'yontem: v3' not in t:
        continue
    satirlar = t.splitlines()
    for i, s in enumerate(satirlar[:-1]):
        if s.startswith('- ') and satirlar[i + 1].startswith('  > '):
            ciftler.append((p.name, s[2:], satirlar[i + 1][4:]))

secim = random.sample(ciftler, min(N, len(ciftler)))
cikti = [f'Toplam madde: {len(ciftler)}, ornek: {len(secim)}\n']
for n, (ad, iddia, alinti) in enumerate(secim, 1):
    cikti.append(f'{n}. [{ad[:50]}]\n   IDDIA: {iddia}\n   ALINTI: {alinti}\n')
Path('kalite_ornek.txt').write_text('\n'.join(cikti), encoding='utf-8')
print(f'{len(ciftler)} madde bulundu, {len(secim)} tanesi kalite_ornek.txt dosyasina yazildi.')