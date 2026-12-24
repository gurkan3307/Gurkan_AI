# GURKAN AI - Salt Okuma Bilgi Bankasi Envanteri
# Bu arac mevcut .md dosyalarini DEGISTIRMEZ veya silmez.
# Yalnizca secilen Obsidian kasasini tarar ve ayri bir rapor klasoru olusturur.

import csv
import hashlib
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox

URL_RE = re.compile(r'https?://[^\s\]\)\}\>"\']+', re.IGNORECASE)
TAG_RE = re.compile(r'(?m)^tags?\s*:\s*(.+)$', re.IGNORECASE)

def sha256_text(text):
    normalized = re.sub(r'\s+', ' ', text).strip().casefold()
    return hashlib.sha256(normalized.encode("utf-8", errors="replace")).hexdigest()

def main():
    root = tk.Tk()
    root.withdraw()
    messagebox.showinfo(
        "GURKAN AI envanter",
        "Obsidian kasanin ana klasorunu sec.\n"
        "Arac notlari degistirmez; yalnizca envanter raporu olusturur."
    )
    folder = filedialog.askdirectory(title="Obsidian kasasinin ana klasorunu sec")
    if not folder:
        return

    vault = Path(folder)
    skip_dirs = {".obsidian", ".trash", ".git", "node_modules", "__pycache__"}
    files = []
    for p in vault.rglob("*.md"):
        if any(part in skip_dirs for part in p.parts):
            continue
        if p.is_file():
            files.append(p)

    records = []
    hashes = Counter()
    folder_counts = Counter()
    total_chars = total_words = total_bytes = 0
    read_errors = 0

    for p in files:
        try:
            raw = p.read_bytes()
            text = raw.decode("utf-8-sig", errors="replace")
            size = len(raw)
            chars = len(text)
            words = len(re.findall(r"\b[\w'-]+\b", text, flags=re.UNICODE))
            urls = URL_RE.findall(text)
            h = sha256_text(text)
            hashes[h] += 1
            rel = str(p.relative_to(vault))
            top_folder = p.relative_to(vault).parts[0] if len(p.relative_to(vault).parts) > 1 else "(ana klasor)"
            folder_counts[top_folder] += 1
            title = p.stem
            for line in text.splitlines()[:30]:
                m = re.match(r'^\s*#\s+(.+?)\s*#*\s*$', line)
                if m:
                    title = m.group(1).strip()
                    break
            tag_match = TAG_RE.search(text[:5000])
            tags = tag_match.group(1).strip() if tag_match else ""
            records.append({
                "relative_path": rel,
                "title": title,
                "characters": chars,
                "words": words,
                "bytes": size,
                "url_count": len(urls),
                "urls": " ; ".join(urls[:30]),
                "tags_line": tags,
                "exact_duplicate_group_size": "",  # ikinci geciste doldurulacak
                "status_flags": "; ".join(
                    flag for flag, cond in [
                        ("bos", chars == 0),
                        ("cok_kisa_100_karakter_alti", chars < 100),
                        ("kisa_300_karakter_alti", chars < 300),
                        ("kaynak_url_yok", len(urls) == 0),
                        ("okuma_kodlama_degisimi_olabilir", "\ufffd" in text),
                    ] if cond
                )
            })
            total_chars += chars
            total_words += words
            total_bytes += size
        except Exception as e:
            read_errors += 1
            records.append({
                "relative_path": str(p.relative_to(vault)),
                "title": p.stem,
                "characters": 0, "words": 0, "bytes": 0, "url_count": 0,
                "urls": "", "tags_line": "", "exact_duplicate_group_size": "",
                "status_flags": "okuma_hatasi: " + str(e)[:160]
            })

    for rec in records:
        try:
            p = vault / rec["relative_path"]
            text = p.read_text(encoding="utf-8-sig", errors="replace")
            count = hashes[sha256_text(text)]
            rec["exact_duplicate_group_size"] = count
            if count > 1:
                rec["status_flags"] = (rec["status_flags"] + "; " if rec["status_flags"] else "") + "tam_icerik_tekrari_adayi"
        except Exception:
            pass

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = vault / f"GURKAN_AI_ENVANTER_RAPORU_{timestamp}"
    out_dir.mkdir(exist_ok=False)

    csv_path = out_dir / "not_envanteri.csv"
    fields = list(records[0].keys()) if records else [
        "relative_path","title","characters","words","bytes","url_count","urls",
        "tags_line","exact_duplicate_group_size","status_flags"
    ]
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)

    dup_groups = sum(1 for n in hashes.values() if n > 1)
    dup_note_count = sum(n for n in hashes.values() if n > 1)
    summary = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "vault_path": str(vault),
        "markdown_files_found": len(files),
        "read_errors": read_errors,
        "total_characters": total_chars,
        "total_words_approx": total_words,
        "total_size_bytes": total_bytes,
        "notes_with_any_url": sum(1 for r in records if r["url_count"] > 0),
        "notes_without_url": sum(1 for r in records if r["url_count"] == 0),
        "notes_under_100_characters": sum(1 for r in records if r["characters"] < 100),
        "notes_under_300_characters": sum(1 for r in records if r["characters"] < 300),
        "exact_duplicate_groups": dup_groups,
        "notes_in_exact_duplicate_groups": dup_note_count,
        "top_level_folders_by_note_count": folder_counts.most_common(30),
        "limitations": [
            "Bu rapor yalnizca yapisal envanterdir; dogrulugu veya ticarilesebilirligi kanitlamaz.",
            "URL bulunmasi kaynagin iddiayi destekledigini kanitlamaz.",
            "Tam tekrar kontrolu bosluklar normalize edilerek yapilir; anlamsal tekrarlar bulunmaz.",
            "Not dosyalari degistirilmemistir."
        ]
    }
    json_path = out_dir / "envanter_ozeti.json"
    json_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    messagebox.showinfo(
        "Envanter tamamlandi",
        f"Markdown dosyasi: {len(files)}\n"
        f"Okuma hatasi: {read_errors}\n"
        f"URL bulunan not: {summary['notes_with_any_url']}\n"
        f"URL olmayan not: {summary['notes_without_url']}\n"
        f"Tam tekrar grubu: {dup_groups}\n\n"
        f"Rapor klasoru:\n{out_dir}\n\n"
        "Kaynak notlar degistirilmedi."
    )

if __name__ == "__main__":
    main()
