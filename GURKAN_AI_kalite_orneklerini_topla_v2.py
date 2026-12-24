# GURKAN AI - Kalite Ornekleme v2
# Notlari DEGISTIRMEZ. Secilen ornekleri ZIP'e kopyalar.
# v1'den farklar:
#  - Klasor adlari kodda gomulu degil: CSV'deki ust klasorler otomatik gruplanir.
#  - Filtre yok: kisa ve URL'siz notlar da ornege girer (en supheli olanlar dahil).
#  - Her grup icin: RASTGELE + KISA + URL'SIZ ornekler ayri etiketlenir.
#  - ZIP icine GRUP_OZETI.csv eklenir (her klasorun genel saglik tablosu).

import csv
import io
import random
import zipfile
from collections import defaultdict
from pathlib import Path
from tkinter import Tk, filedialog, messagebox

SEED = 20261029
RANDOM_PER_GROUP = 10      # filtresiz rastgele
SHORT_PER_GROUP = 5        # 300 karakter alti
NO_URL_PER_GROUP = 5       # URL'si olmayan
MAX_GROUPS = 40            # asiri cok klasor varsa en kalabaliklari al


def to_int(value):
    try:
        return int(float(value or 0))
    except ValueError:
        return 0


def top_folder(rel):
    parts = rel.replace("\\", "/").split("/")
    return parts[0] if len(parts) > 1 else "(ana klasor)"


def safe_name(name):
    return "".join(c if c.isalnum() or c in " -_()" else "_" for c in name).strip()


def main():
    root = Tk()
    root.withdraw()
    messagebox.showinfo(
        "GURKAN AI - Ornekleme v2",
        "1) not_envanteri.csv dosyasini sec.\n"
        "2) Obsidian vault ana klasorunu sec.\n"
        "Notlar degistirilmez; ornekler ZIP'e kopyalanir."
    )

    csv_path = filedialog.askopenfilename(
        title="not_envanteri.csv sec",
        filetypes=[("CSV", "*.csv"), ("Hepsi", "*.*")],
    )
    if not csv_path:
        return
    vault_path = filedialog.askdirectory(title="Vault ana klasorunu sec")
    if not vault_path:
        return

    with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    groups = defaultdict(list)
    for row in rows:
        rel = row.get("relative_path", "")
        if not rel:
            continue
        groups[top_folder(rel)].append(row)

    biggest = sorted(groups, key=lambda g: len(groups[g]), reverse=True)[:MAX_GROUPS]

    rng = random.Random(SEED)
    chosen = []       # (grup, ornek_turu, row)
    summary = []

    for g in sorted(biggest):
        items = groups[g]
        used = set()

        def pick(pool, n, label):
            pool = [r for r in pool if r["relative_path"] not in used]
            rng.shuffle(pool)
            for r in pool[:n]:
                used.add(r["relative_path"])
                chosen.append((g, label, r))

        pick(list(items), RANDOM_PER_GROUP, "rastgele")
        pick([r for r in items if to_int(r.get("characters")) < 300], SHORT_PER_GROUP, "kisa")
        pick([r for r in items if to_int(r.get("url_count")) == 0], NO_URL_PER_GROUP, "url_yok")

        n = len(items)
        summary.append({
            "klasor": g,
            "not_sayisi": n,
            "kisa_300_alti": sum(1 for r in items if to_int(r.get("characters")) < 300),
            "url_yok": sum(1 for r in items if to_int(r.get("url_count")) == 0),
            "tekrar_adayi": sum(1 for r in items if "tam_icerik_tekrari_adayi" in (r.get("status_flags") or "")),
            "ort_karakter": round(sum(to_int(r.get("characters")) for r in items) / n) if n else 0,
        })

    out_path = filedialog.asksaveasfilename(
        title="ZIP kaydet",
        defaultextension=".zip",
        initialfile="GURKAN_AI_Kalite_Ornekleri_v2.zip",
        filetypes=[("ZIP", "*.zip")],
    )
    if not out_path:
        return

    vault = Path(vault_path).resolve()
    copied, missing = 0, 0
    manifest = io.StringIO()
    mw = csv.DictWriter(manifest, fieldnames=[
        "klasor", "ornek_turu", "relative_path", "title", "characters",
        "words", "url_count", "urls", "status_flags"])
    mw.writeheader()

    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for g, label, row in chosen:
            rel = row["relative_path"]
            src = (vault / rel).resolve()
            try:
                src.relative_to(vault)
            except ValueError:
                missing += 1
                continue
            if not src.is_file():
                missing += 1
                continue
            arc = f"{safe_name(g)}/{label}/{rel.replace(chr(92), '/').split('/')[-1]}"
            # ayni isimli dosya cakismasin diye
            if arc in zf.namelist():
                arc = f"{safe_name(g)}/{label}/{copied}_{arc.split('/')[-1]}"
            zf.write(src, arc)
            copied += 1
            mw.writerow({
                "klasor": g, "ornek_turu": label, "relative_path": rel,
                "title": row.get("title", ""), "characters": row.get("characters", ""),
                "words": row.get("words", ""), "url_count": row.get("url_count", ""),
                "urls": row.get("urls", ""), "status_flags": row.get("status_flags", ""),
            })

        zf.writestr("ORNEK_LISTESI.csv", manifest.getvalue().encode("utf-8-sig"))

        sbuf = io.StringIO()
        sw = csv.DictWriter(sbuf, fieldnames=list(summary[0].keys()) if summary else ["klasor"])
        sw.writeheader()
        sw.writerows(summary)
        zf.writestr("GRUP_OZETI.csv", sbuf.getvalue().encode("utf-8-sig"))

    messagebox.showinfo(
        "Tamamlandi",
        f"Klasor (grup) sayisi: {len(biggest)}\n"
        f"Kopyalanan not: {copied}\n"
        f"Bulunamayan not: {missing}\n\n"
        f"ZIP:\n{out_path}\n\nNotlar degistirilmedi."
    )


if __name__ == "__main__":
    main()
