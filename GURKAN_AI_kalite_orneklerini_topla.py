# GURKAN AI - Bilgi Bankasi Kalite Ornegi Disari Aktarici
# Mevcut Markdown notlarini degistirmez. Yalnizca secili ornekleri ZIP'e kopyalar.
# Windows 11 / Python 3.x

import csv
import random
import zipfile
from pathlib import Path
from tkinter import Tk, filedialog, messagebox

SEED = 20261029
SAMPLE_PER_GROUP = 10

def main():
    root = Tk()
    root.withdraw()
    messagebox.showinfo(
        "GURKAN AI - Ornekleme",
        "1) not_envanteri.csv dosyasini sec.\n"
        "2) GURKAN_AI_Bilgi_Bankasi vault klasorunu sec.\n"
        "Arac notlari degistirmez; secilen ornekleri ZIP'e koyar."
    )

    csv_path = filedialog.askopenfilename(
        title="not_envanteri.csv dosyasini sec",
        filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
    )
    if not csv_path:
        return

    vault_path = filedialog.askdirectory(title="GURKAN_AI_Bilgi_Bankasi klasorunu sec")
    if not vault_path:
        return

    with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    groups = {
        "01_Kaynak_Kontrollu": [],
        "02_B2B_Otomasyon": [],
        "03_SaaS_Gelir": [],
        "04_Bilgi_Genel": [],
        "05_Ham_Alintilar": [],
    }

    for row in rows:
        rel = row.get("relative_path", "").replace("/", "\\")
        folder = rel.rsplit("\\", 1)[0] if "\\" in rel else ""
        if folder == "10 - Kaynak Kontrollu Bilgiler":
            groups["01_Kaynak_Kontrollu"].append(row)
        elif folder == "Paket_02_B2B_Is_Akisi_Otomasyonu":
            groups["02_B2B_Otomasyon"].append(row)
        elif folder == "Paket_05_SaaS_ve_Gelir_Modelleri":
            groups["03_SaaS_Gelir"].append(row)
        elif folder == "Bilgi":
            groups["04_Bilgi_Genel"].append(row)
        elif folder == "10b - Ham Alintilar":
            groups["05_Ham_Alintilar"].append(row)

    rng = random.Random(SEED)
    chosen = []
    for group_name, candidates in groups.items():
        # Prefer notes with content and at least one URL; do not treat URL as proof of quality.
        candidates = [
            r for r in candidates
            if int(float(r.get("characters") or 0)) >= 300
        ]
        with_urls = [r for r in candidates if int(float(r.get("url_count") or 0)) > 0]
        pool = with_urls if len(with_urls) >= SAMPLE_PER_GROUP else candidates
        rng.shuffle(pool)
        for row in pool[:SAMPLE_PER_GROUP]:
            row = dict(row)
            row["_sample_group"] = group_name
            chosen.append(row)

    out_path = filedialog.asksaveasfilename(
        title="Ornek notlar ZIP dosyasini kaydet",
        defaultextension=".zip",
        initialfile="GURKAN_AI_Kalite_Ornekleri.zip",
        filetypes=[("ZIP archive", "*.zip")]
    )
    if not out_path:
        return

    vault = Path(vault_path).resolve()
    copied = []
    missing = []
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        # Include a CSV manifest for traceability.
        manifest_path = "ORNEK_LISTESI.csv"
        fieldnames = ["sample_group", "relative_path", "title", "characters", "words", "url_count", "urls", "status_flags"]
        import io
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=fieldnames)
        writer.writeheader()
        for row in chosen:
            source = (vault / row["relative_path"]).resolve()
            try:
                source.relative_to(vault)
            except ValueError:
                missing.append(row["relative_path"])
                continue
            if not source.is_file():
                missing.append(row["relative_path"])
                continue
            arcname = f"{row['_sample_group']}/{row['relative_path'].replace(chr(92), '/')}"
            zf.write(source, arcname)
            copied.append(row)
            writer.writerow({
                "sample_group": row["_sample_group"],
                "relative_path": row.get("relative_path", ""),
                "title": row.get("title", ""),
                "characters": row.get("characters", ""),
                "words": row.get("words", ""),
                "url_count": row.get("url_count", ""),
                "urls": row.get("urls", ""),
                "status_flags": row.get("status_flags", ""),
            })
        zf.writestr(manifest_path, buf.getvalue().encode("utf-8-sig"))

    messagebox.showinfo(
        "Tamamlandi",
        f"ZIP olusturuldu.\nKopyalanan not: {len(copied)}\nBulunamayan not: {len(missing)}\n\n"
        f"Dosya:\n{out_path}\n\n"
        "Notlarin orijinalleri degistirilmedi."
    )

if __name__ == "__main__":
    main()
