"""JARVIS — Obsidian bilgi bankasi icin SALT OKUNUR on denetim.

Sadece .md dosyalarini okur. Obsidian kasasindaki hicbir dosyayi degistirmez.
Raporlar bu Python dosyasinin yanina yazilir (CSV ve Markdown).
Kaynak baglantisinin varligi, bilginin dogrulugunu kanitlamaz.

Kullanim:
    python jarvis_obsidian_denetim.py
    python jarvis_obsidian_denetim.py "D:\\klasor\\ObsidianVault"
"""
from __future__ import annotations

import csv
import hashlib
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

DEFAULT_VAULT = Path(r"D:\GURKANUS27 Yapay Zeka\GURKAN_AI_Bilgi_Bankasi")
MAX_SIZE = 200_000  # JARVIS ile ayni boyut siniri
URL_PATTERN = re.compile(r"https?://[^\s<>\]\[\)\(\"'`]+", re.I)
META_PATTERN = re.compile(r"^([\w-]+)\s*:\s*(.*)$")


def get_meta_and_body(content: str) -> tuple[dict[str, str], str]:
    lines = content.lstrip("\ufeff").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, content
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        return {}, content
    meta: dict[str, str] = {}
    for line in lines[1:end]:
        match = META_PATTERN.match(line)
        if match:
            meta[match.group(1).casefold()] = match.group(2).strip().strip("'\"")
    return meta, "\n".join(lines[end + 1:])


def normalize_status(meta: dict[str, str]) -> str:
    status = (meta.get("durum") or meta.get("status") or "").casefold().strip()
    simplified = status.replace("_", " ").replace("-", " ")
    if not status:
        return "Etiketsiz"
    if "taslak" in simplified or "draft" in simplified:
        return "Taslak"
    if "test" in simplified and ("edildi" in simplified or "verified" in simplified):
        return "Test edildi etiketi"
    if "doğrulan" in simplified or "dogrulan" in simplified or "verified" in simplified:
        return "Doğrulandı etiketi"
    return "Diğer etiket"


def analyze_note(path: Path, vault: Path) -> dict[str, object]:
    rel = path.relative_to(vault).as_posix()
    try:
        raw = path.read_bytes()
        content = raw.decode("utf-8-sig")
    except (OSError, UnicodeError) as exc:
        return {"dosya": rel, "durum": "Okunamadı", "kelime": 0,
                "kaynak": 0, "tarih": "", "ozet": "", "hash": "", "hata": type(exc).__name__}
    meta, body = get_meta_and_body(content)
    urls = set(URL_PATTERN.findall(content))
    words = re.findall(r"\b\w+\b", body, re.UNICODE)
    # Meta alaninda bir tarih olmasi, kaynak kontrolu yapildigini kanitlamaz.
    date = meta.get("dogrulama_tarihi") or meta.get("doğrulama_tarihi") or ""
    normalized = re.sub(r"\s+", " ", body.casefold()).strip()
    digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest() if normalized else ""
    return {"dosya": rel, "durum": normalize_status(meta), "kelime": len(words),
            "kaynak": len(urls), "tarih": date, "ozet": "", "hash": digest, "hata": ""}


def run(vault: Path, base_dir: Path) -> tuple[Path, Path, list[dict[str, object]]]:
    if not vault.is_dir():
        raise FileNotFoundError(f"Obsidian kasasi bulunamadi: {vault}")
    rows = []
    skipped_big = 0
    for file in sorted(vault.rglob("*.md")):
        rel = file.relative_to(vault)
        if any(part.startswith(".") for part in rel.parts) or file.is_symlink() or not file.is_file():
            continue
        try:
            if file.stat().st_size > MAX_SIZE:
                skipped_big += 1
                continue
        except OSError:
            continue
        rows.append(analyze_note(file, vault))

    # Sadece tam metni ayni olan notlari isaretle. Benzer konulari kopya sayma.
    duplicates: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        if row["hash"]:
            duplicates[str(row["hash"])].append(str(row["dosya"]))

    for row in rows:
        issues = []
        if row["hata"]:
            issues.append("Dosya okunamadi")
        else:
            if row["durum"] == "Etiketsiz":
                issues.append("Durum etiketi yok")
            if int(row["kaynak"]) == 0:
                issues.append("URL kaynagi yok")
            if int(row["kelime"]) < 100:
                issues.append("100 kelimeden kisa")
            if row["hash"] and len(duplicates[str(row["hash"])]) > 1:
                issues.append("Baska bir notla ayni govde")
        row["ozet"] = "; ".join(issues) if issues else "On kontrol belirgin eksik bulmadi"

    csv_path = base_dir / "jarvis_not_denetimi.csv"
    md_path = base_dir / "jarvis_not_denetimi.md"
    cols = ["dosya", "durum", "kelime", "kaynak", "tarih", "ozet"]
    with csv_path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore", delimiter=";")
        writer.writeheader()
        writer.writerows(rows)

    totals = Counter(str(r["durum"]) for r in rows)
    missing_urls = sum(int(r["kaynak"]) == 0 for r in rows)
    short_notes = sum(int(r["kelime"]) < 100 for r in rows)
    dup_groups = [group for group in duplicates.values() if len(group) > 1]
    lines = [
        "# JARVIS Obsidian — Ön Denetim Raporu", "",
        f"**Oluşturma:** {datetime.now().astimezone().isoformat(timespec='minutes')}",
        f"**Kasa:** `{vault}`", f"**Taranan not:** {len(rows)}",
        f"**Boyut nedeniyle atlanan:** {skipped_big}", "",
        "> Bu rapor otomatik metaveri kontrolüdür. URL bulunması, doğrulama etiketi veya yüksek OCR güveni bilginin doğru olduğunu kanıtlamaz. Web sitelerine erişilmedi, içeriklerin doğruluğu incelenmedi.", "",
        "## Durum etiketleri", "",
    ]
    lines.extend(f"- {k}: **{v}**" for k, v in sorted(totals.items()))
    lines += ["", "## Ön kontrol sonuçları", "",
              f"- Kaynak URL'si bulunmayan not: **{missing_urls}**",
              f"- 100 kelimeden kısa not: **{short_notes}**",
              f"- Birebir aynı gövdeye sahip not grubu: **{len(dup_groups)}**", "",
              "## İlk incelenecek notlar", "",
              "| Not | Etiket | URL sayısı | İnceleme nedeni |",
              "|---|---|---:|---|"]
    priority = sorted(rows, key=lambda r: (
        r["durum"] != "Etiketsiz", int(r["kaynak"]) != 0, int(r["kelime"]) >= 100, str(r["dosya"])))
    for r in priority[:25]:
        escaped_name = str(r["dosya"]).replace("|", "\\|")
        escaped_issue = str(r["ozet"]).replace("|", "\\|")
        lines.append(f"| {escaped_name} | {r['durum']} | {r['kaynak']} | {escaped_issue} |")
    lines += ["", "## Sonraki adımlar", "",
              "1. Kaynaksız notlara güvenilir birincil kaynak ekle; URL'nin içeriğini elle kontrol et.",
              "2. Kaynakta karşılığı olmayan iddiaları taslak olarak bırak.",
              "3. Yalnızca gerçekten test edilen bilgileri 'uygulamada test edildi' diye etiketle.",
              "4. Güncellenen notları JARVIS içinde `/indeksle` ile yeniden indeksle.", ""]
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return csv_path, md_path, rows


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_VAULT
    try:
        csv_report, md_report, data = run(target, Path(__file__).resolve().parent)
    except (OSError, ValueError) as exc:
        print(f"[HATA] {exc}")
        raise SystemExit(1)
    print(f"[OK] {len(data)} Markdown notu incelendi (salt okunur).")
    print(f"[RAPOR] {md_report}")
    print(f"[CSV]   {csv_report}")
    print("[NOT] Kaynak URL'si veya durum etiketi, bilginin dogru oldugunu tek basina kanitlamaz.")
