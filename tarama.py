from pathlib import Path
from bilgi_aktar import kaynak_var

VAULT = Path(r'D:\GURKANUS27 Yapay Zeka\GURKAN_AI_Bilgi_Bankasi')
klasorler = {}
kaynaksizlar = []

for p in VAULT.rglob('*.md'):
    ust = p.relative_to(VAULT).parts[0] if len(p.relative_to(VAULT).parts) > 1 else '(kök)'
    metin = p.read_text(encoding='utf-8', errors='replace')
    var = kaynak_var(metin)
    k = klasorler.setdefault(ust, [0, 0])
    k[0 if var else 1] += 1
    if not var:
        kaynaksizlar.append(str(p.relative_to(VAULT)))

top_k = sum(v[0] for v in klasorler.values())
top_t = sum(v[1] for v in klasorler.values())
print(f"{'KLASÖR':45} {'KAYNAKLI':>9} {'KAYNAKSIZ':>10}")
for ad, (a, b) in sorted(klasorler.items()):
    print(f"{ad[:45]:45} {a:>9} {b:>10}")
print(f"\nTOPLAM kaynaklı: {top_k}   kaynaksız: {top_t}")

Path('kaynaksiz_liste.txt').write_text('\n'.join(sorted(kaynaksizlar)), encoding='utf-8')
print("Kaynaksız notların listesi: kaynaksiz_liste.txt")