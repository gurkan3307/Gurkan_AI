import os, re, sys, shutil, zipfile, py_compile
from datetime import datetime

klasor = os.path.dirname(os.path.abspath(__file__))
uygula = "--uygula" in sys.argv
koru = {"kontrol.py", "arsivle.py"}

dosyalar = [f for f in os.listdir(klasor) if f.endswith(".py") and f not in koru]
gruplar, tasinacak = {}, {}

for ad in dosyalar:
    yol = os.path.join(klasor, ad)
    if os.path.getsize(yol) == 0:
        tasinacak[ad] = "BOŞ"
        continue
    try:
        py_compile.compile(yol, doraise=True)
    except Exception:
        tasinacak[ad] = "BOZUK"
        continue
    taban = re.sub(r"_(v\d+(_\d+)*)$", "", ad[:-3])
    gruplar.setdefault(taban, []).append(ad)

for taban, liste in gruplar.items():
    if len(liste) > 1:
        liste.sort(key=lambda a: os.path.getmtime(os.path.join(klasor, a)), reverse=True)
        for eski in liste[1:]:
            tasinacak[eski] = f"ESKİ SÜRÜM (kalan: {liste[0]})"

kalan = [f for f in dosyalar if f not in tasinacak]
for ad in list(tasinacak):
    modul = ad[:-3]
    for k in kalan:
        kaynak = open(os.path.join(klasor, k), encoding="utf-8", errors="ignore").read()
        if re.search(rf"^\s*(from|import)\s+{re.escape(modul)}\b", kaynak, re.M):
            print(f"  KORUNDU: {ad} (içe aktaran: {k})")
            del tasinacak[ad]
            break

print(f"\n{'UYGULANIYOR' if uygula else 'DENEME MODU'}: {len(tasinacak)} dosya taşınacak\n")
for ad, neden in sorted(tasinacak.items()):
    print(f"  {ad}  ->  {neden}")

if uygula and tasinacak:
    damga = datetime.now().strftime("%Y%m%d_%H%M")
    yedek = os.path.join(klasor, f"YEDEK_{damga}.zip")
    with zipfile.ZipFile(yedek, "w", zipfile.ZIP_DEFLATED) as z:
        for ad in dosyalar:
            z.write(os.path.join(klasor, ad), ad)
    arsiv = os.path.join(klasor, "_arsiv")
    os.makedirs(arsiv, exist_ok=True)
    for ad in tasinacak:
        shutil.move(os.path.join(klasor, ad), os.path.join(arsiv, ad))
    print(f"\nYedek: {yedek}\nTaşındı: {len(tasinacak)} dosya -> _arsiv")
elif not uygula:
    print("\nHiçbir şey değişmedi. Uygun görürsen: python arsivle.py --uygula")