import os, json, ast

KOK = os.path.dirname(os.path.abspath(__file__))
ATLA = {"venv", ".venv", "__pycache__", "site-packages", "node_modules", ".git", "wiki_veri"}

def get_imports(yol):
    try:
        with open(yol, "r", encoding="utf-8") as f:
            agac = ast.parse(f.read(), filename=yol)
    except Exception:
        return None
    sonuc = []
    for n in ast.walk(agac):
        if isinstance(n, ast.Import):
            for a in n.names:
                sonuc.append(a.name)
        elif isinstance(n, ast.ImportFrom) and n.module:
            sonuc.append(n.module)
    return sorted(set(sonuc))

harita = {}
okunamayan = []
for klasor, altlar, dosyalar in os.walk(KOK):
    altlar[:] = [a for a in altlar if a not in ATLA]
    for ad in dosyalar:
        if ad.endswith(".py"):
            yol = os.path.join(klasor, ad)
            goreli = os.path.relpath(yol, KOK)
            r = get_imports(yol)
            if r is None:
                okunamayan.append(goreli)
            else:
                harita[goreli] = r

cikti = {"harita": harita, "okunamayan": okunamayan}
hedef = os.path.join(KOK, "dependency_map.json")
with open(hedef, "w", encoding="utf-8") as f:
    json.dump(cikti, f, ensure_ascii=False, indent=2)
print("Yazildi:", hedef, "| dosya:", len(harita), "| okunamayan:", len(okunamayan))