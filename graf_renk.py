import colorsys
import json
import shutil
from pathlib import Path

VAULT = Path(r'D:\GURKANUS27 Yapay Zeka\GURKAN_AI_Bilgi_Bankasi')
AYAR = VAULT / '.obsidian' / 'graph.json'

klasorler = sorted(p.name for p in VAULT.iterdir() if p.is_dir() and not p.name.startswith('.'))

ayar = {}
if AYAR.is_file():
    shutil.copy2(AYAR, AYAR.with_name('graph.json.yedek'))
    ayar = json.loads(AYAR.read_text(encoding='utf-8'))

gruplar = []
for i, ad in enumerate(klasorler):
    h = (i * 0.618033988749895) % 1.0
    r, g, b = colorsys.hls_to_rgb(h, 0.60, 0.75)
    rgb = (int(r * 255) << 16) | (int(g * 255) << 8) | int(b * 255)
    gruplar.append({'query': f'path:"{ad}/"', 'color': {'a': 1, 'rgb': rgb}})
    print(f'#{rgb:06x}  {ad}')

ayar['colorGroups'] = gruplar
AYAR.parent.mkdir(exist_ok=True)
AYAR.write_text(json.dumps(ayar, indent=2, ensure_ascii=False), encoding='utf-8')
print(f'\n{len(gruplar)} klasore renk atandi. Yedek: graph.json.yedek')