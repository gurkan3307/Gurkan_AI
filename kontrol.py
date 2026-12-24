import os, re, ast, py_compile
from datetime import datetime

klasor = os.path.dirname(os.path.abspath(__file__))
satirlar, bozuk = [], []

for ad in sorted(os.listdir(klasor)):
    if not ad.endswith(".py") or ad == "kontrol.py":
        continue
    yol = os.path.join(klasor, ad)
    boyut = os.path.getsize(yol) // 1024
    tarih = datetime.fromtimestamp(os.path.getmtime(yol)).strftime("%d.%m %H:%M")
    try:
        py_compile.compile(yol, doraise=True)
        durum = "OK"
    except Exception as e:
        durum = "BOZUK"
        bozuk.append((ad, str(e).strip().splitlines()[-1]))
    try:
        agac = ast.parse(open(yol, encoding="utf-8").read())
        aciklama = (ast.get_docstring(agac) or "").split("\n")[0][:70]
        fonk = [n.name for n in agac.body if isinstance(n, ast.FunctionDef)][:5]
    except Exception:
        aciklama, fonk = "", []
    taban = re.sub(r"_(v\d+(_\d+)?|uygula)$", "", ad[:-3])
    satirlar.append(f"{taban} | {ad} | {boyut}KB | {tarih} | {durum} | {aciklama} | {', '.join(fonk)}")

satirlar.sort()
cikti = "\n".join(satirlar)
cikti += f"\n\nTOPLAM: {len(satirlar)}  BOZUK: {len(bozuk)}\n"
for ad, hata in bozuk:
    cikti += f"BOZUK {ad}: {hata}\n"

open(os.path.join(klasor, "envanter.txt"), "w", encoding="utf-8").write(cikti)
print(cikti)