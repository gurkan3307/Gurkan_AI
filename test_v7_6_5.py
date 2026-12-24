from pathlib import Path
import ast
b=Path(__file__).parent
a=(b/"gurkan_ai_hub_v7_6_5_ESNEK_PAKET.py").read_text(encoding="utf-8")
r=(b/"gurkan_ai_bilgi_uret_v7_6_5.py").read_text(encoding="utf-8")
ast.parse(a); ast.parse(r)
checks={
"app sürümü":'APP_VERSION = "v7.6.5"' in a,
"paket seçenekleri":'[100, 250, 500, 750, 1000, 1500, 2000, 3000, 5000]' in a,
"buton seçimi yazıyor":"Seçtiğim {paket_secimi:,} Notu Üret" in a,
"seçim üreticiye aktarılıyor":"str(gercek_paket)" in a,
"üretici argümanı okuyor":"secilen_paket = int(sys.argv[1])" in r,
"5000 güvenlik üst sınırı":"min(secilen_paket, 5000)" in r,
"toplam hedef sınırı":"min(HEDEF_NOT, mevcut + MAX_YENI_NOT)" in r,
"konu listesi":(b/"konular.txt").exists()
}
for k,v in checks.items(): print(("[PASS] " if v else "[FAIL] ")+k)
print(f"{sum(checks.values())}/{len(checks)} PASS")
assert all(checks.values())
