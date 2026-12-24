import os, re

klasor = os.path.dirname(os.path.abspath(__file__))
dosyalar = [f[:-3] for f in os.listdir(klasor) if f.endswith(".py")]
ice, dis = {}, {}

for m in dosyalar:
    kaynak = open(os.path.join(klasor, m + ".py"), encoding="utf-8", errors="ignore").read()
    bulunan = set(re.findall(r"^\s*(?:from|import)\s+([A-Za-z0-9_]+)", kaynak, re.M))
    ice[m] = sorted(b for b in bulunan if b in dosyalar and b != m)
    for b in ice[m]:
        dis.setdefault(b, []).append(m)

satir = []
for m in sorted(dosyalar):
    kim = ", ".join(dis.get(m, [])) or "-"
    ne = ", ".join(ice[m]) or "-"
    satir.append(f"{m}\n   çağırır : {ne}\n   çağrılır: {kim}")

cikti = "\n".join(satir)
open(os.path.join(klasor, "harita.txt"), "w", encoding="utf-8").write(cikti)
print(cikti)