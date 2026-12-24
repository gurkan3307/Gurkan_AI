# GURKAN AI - Temizlik (once DRY-RUN, onayla sonra uygula)
# 1) Guvenilmez klasorleri SILMEDEN vault disindaki karantina klasorune tasir.
# 2) 'Bilgi' klasorunde hedefi vault'ta olmayan [[wikilink]]'leri temizler.
# Uygulamadan once rapor uretir. Uygulama sorusunun varsayilani HAYIR'dir.
# Duzenlenen her Bilgi notunun orijinali raporun yedek klasorune kopyalanir.

import csv
import re
import shutil
from datetime import datetime
from pathlib import Path
from tkinter import Tk, filedialog, messagebox

# --- Buradan duzenleyebilirsin ---------------------------------------------
KARANTINAYA_TASI = [
    "08 - Paket_07_Yapay_Zeka_ve_Muhendislik",
    "Paket_01_ETicaret_ve_Katalog",
    "Paket_02_B2B_Is_Akisi_Otomasyonu",
    "Paket_03_Medya_ve_Icerik_Studyosu",
    "Paket_04_Kod_ve_Veri_Analiz_Mimarisi",
    "Paket_05_SaaS_ve_Gelir_Modelleri",
    "Paket_Uzay_Teknolojileri",
    "11 - Kaynak Adaylari",
    "11 - Paket 09 Kaynak Adayları",
    "00 - Taslak Kaynaksiz",
]
LINK_TEMIZLENECEK = ["Bilgi"]
SKIP_DIRS = {".obsidian", ".trash", ".git", "node_modules", "__pycache__"}
# ----------------------------------------------------------------------------

LINK_RE = re.compile(r"\[\[([^\]\|#]+)(?:#[^\]\|]*)?(?:\|([^\]]*))?\]\]")
LIST_LINK_RE = re.compile(r"^\s*[-*]\s*\[\[[^\]]+\]\]\s*$")
HEADING_RE = re.compile(r"^##\s+İlgili Konular\s*$")


def iter_md(base):
    for p in base.rglob("*.md"):
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.is_file():
            yield p


def clean_links(text, existing):
    """Donus: (yeni_metin, silinen_link_sayisi)"""
    removed = 0
    out = []
    for line in text.split("\n"):
        raw = line.rstrip("\r")
        eol = line[len(raw):]
        m = LINK_RE.search(raw)
        if m and LIST_LINK_RE.match(raw):
            if m.group(1).strip().casefold() not in existing:
                removed += 1
                continue  # satiri komple at
            out.append(line)
            continue

        def repl(mm):
            nonlocal removed
            if mm.group(1).strip().casefold() in existing:
                return mm.group(0)
            removed += 1
            return (mm.group(2) or mm.group(1)).strip()

        out.append(LINK_RE.sub(repl, raw) + eol)

    new = "\n".join(out)
    # icinde hic madde kalmayan 'Ilgili Konular' basligini sil
    lines = new.split("\n")
    res, i = [], 0
    while i < len(lines):
        if HEADING_RE.match(lines[i].rstrip("\r")):
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j >= len(lines) or lines[j].startswith("#") or lines[j].startswith("**Kaynak"):
                i = j
                continue
        res.append(lines[i])
        i += 1
    return "\n".join(res), removed


def main():
    root = Tk()
    root.withdraw()
    root.attributes('-topmost', True)
    print("Klasor secme penceresi acilacak (arkada kalirsa Alt+Tab yap)...")
    folder = filedialog.askdirectory(parent=root, title="Obsidian vault ana klasoru (GURKAN_AI_Bilgi_Bankasi)")
    if not folder:
        return
    vault = Path(folder).resolve()
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_dir = vault.parent / f"GURKAN_AI_TEMIZLIK_RAPORU_{ts}"
    quarantine = vault.parent / f"{vault.name}_Karantina"
    report_dir.mkdir(parents=True, exist_ok=False)

    # 1) tasinacak notlar
    to_move = []
    per_folder = {}
    for name in KARANTINAYA_TASI:
        d = vault / name
        if not d.is_dir():
            per_folder[name] = "KLASOR YOK"
            continue
        files = list(iter_md(d))
        per_folder[name] = len(files)
        for p in files:
            to_move.append(p)
    move_set = {p.resolve() for p in to_move}

    # 2) kalan notlarin adlari (link hedefi olarak gecerli olanlar)
    existing = set()
    for p in iter_md(vault):
        if p.resolve() not in move_set:
            existing.add(p.stem.strip().casefold())

    # 3) link temizligi plani
    edits = []   # (path, yeni_metin, silinen)
    total_removed = 0
    sample = []
    for name in LINK_TEMIZLENECEK:
        d = vault / name
        if not d.is_dir():
            continue
        for p in iter_md(d):
            try:
                with open(p, "r", encoding="utf-8-sig", newline="") as f:
                    text = f.read()
            except Exception:
                continue
            new, n = clean_links(text, existing)
            if n > 0 and new != text:
                edits.append((p, new, n))
                total_removed += n
                if len(sample) < 20:
                    sample.append((str(p.relative_to(vault)), n))

    # rapor
    with open(report_dir / "tasinacaklar.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["relative_path", "yeni_yer"])
        for p in to_move:
            rel = p.relative_to(vault)
            w.writerow([str(rel), str(quarantine / rel)])
    with open(report_dir / "link_temizligi.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["relative_path", "silinen_link"])
        for p, _, n in edits:
            w.writerow([str(p.relative_to(vault)), n])
    with open(report_dir / "OZET.txt", "w", encoding="utf-8") as f:
        f.write(f"Vault: {vault}\nKarantina: {quarantine}\n\n")
        for k, v in per_folder.items():
            f.write(f"{k}: {v}\n")
        f.write(f"\nTasinacak toplam not: {len(to_move)}\n")
        f.write(f"Duzenlenecek Bilgi notu: {len(edits)}\n")
        f.write(f"Silinecek/duzlestirilecek wikilink: {total_removed}\n")
        f.write(f"Gecerli link hedefi (kalan not adi): {len(existing)}\n")

    print("\n" + "=" * 60)
    print("DRY-RUN BITTI - HICBIR SEY DEGISMEDI")
    print(f"Tasinacak not          : {len(to_move)}")
    print(f"Duzenlenecek Bilgi notu: {len(edits)}")
    print(f"Temizlenecek wikilink  : {total_removed}")
    print(f"Rapor klasoru          : {report_dir}")
    print("=" * 60)
    cevap = input("Uygulamak icin buyuk harfle UYGULA yaz (baska bir sey = iptal): ").strip()
    if cevap != "UYGULA":
        print("Iptal edildi. Hicbir sey degistirilmedi.")
        return
    print("Uygulaniyor, bekle...")

    # UYGULA
    backup = report_dir / "yedek_bilgi_orijinalleri"
    moved, edited, errors = 0, 0, []
    for p, new, _ in edits:
        try:
            rel = p.relative_to(vault)
            dst = backup / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dst)
            with open(p, "w", encoding="utf-8", newline="") as f:
                f.write(new)
            edited += 1
        except Exception as e:
            errors.append(f"EDIT {p}: {e}")
    for p in to_move:
        try:
            rel = p.relative_to(vault)
            dst = quarantine / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(p), str(dst))
            moved += 1
        except Exception as e:
            errors.append(f"MOVE {p}: {e}")
    if errors:
        (report_dir / "HATALAR.txt").write_text("\n".join(errors), encoding="utf-8")

    print(f"\nTAMAMLANDI -> Tasinan: {moved} | Duzenlenen: {edited} | Hata: {len(errors)}")
    messagebox.showinfo(
        "Tamamlandi",
        f"Tasinan: {moved}\nDuzenlenen: {edited}\nHata: {len(errors)}\n\n"
        f"Geri almak icin tasinacaklar.csv'deki 'yeni_yer' -> 'relative_path' yonunde tasi,\n"
        f"duzenlenen notlarin orijinalleri: yedek_bilgi_orijinalleri\n\nSONRA: RAG'i yeniden indeksle."
    )


if __name__ == "__main__":
    main()
