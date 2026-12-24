# -*- coding: utf-8 -*-
"""
GURKAN AI v7.3 - Salt Okunur Teshis Araci
- Kaynak dosyalari degistirmez.
- Python kodunu calistirmaz.
- compile() ile bellek ici sozdizimi kontrolu yapar; pyc/__pycache__ olusturmaz.
- SHA-256, dosya boyutu, yedek karsilastirmasi, satir baglami ve v7.2/v7.3 fark raporu uretir.

Kullanim:
  1) Bu dosyayi GURKAN_AI klasorune koyun.
  2) CMD'de o klasore gecin.
  3) python gurkan_ai_v73_teshis.py
"""

from pathlib import Path
from datetime import datetime
import hashlib
import difflib
import sys

TARGET = Path("gurkan_ai_hub_v7_3.py")
REFERENCE = Path("gurkan_ai_hub_v7_2.py")
BACKUP_PATTERNS = ("_backup_v7_3*.py", "*backup*v7_3*.py")
CONTEXT_RANGES = ((1079, 1089), (1167, 1177))
REPORT_DIR = Path("GURKAN_AI_Teshis_Raporlari")


def sha256_file(path: Path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path: Path):
    # Python kaynak dosyalari icin BOM dahil UTF-8 dene, sonra sistem kodlamasina dusme.
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "cp1254"):
        try:
            return raw.decode(encoding), encoding
        except UnicodeDecodeError:
            pass
    return raw.decode("utf-8", errors="replace"), "utf-8 (replace)"


def fmt_file(path: Path):
    return (
        f"- Dosya: `{path.name}`\n"
        f"- Boyut: {path.stat().st_size:,} byte\n"
        f"- SHA-256: `{sha256_file(path)}`"
    )


def line_context(text: str, start: int, end: int):
    lines = text.splitlines()
    actual_end = min(end, len(lines))
    if start > len(lines):
        return f"(Dosyada yalnizca {len(lines)} satir var; {start}. satir mevcut degil.)"
    width = len(str(actual_end))
    return "\n".join(
        f"{i:>{width}} | {lines[i-1]}"
        for i in range(start, actual_end + 1)
    )


def main():
    cwd = Path.cwd()
    out = [
        "# GURKAN AI v7.3 Salt Okunur Teshis Raporu",
        "",
        f"- Tarih: {datetime.now().astimezone().isoformat(timespec='seconds')}",
        f"- Calisma klasoru: `{cwd}`",
        "- Bu arac kaynak dosyalari degistirmez ve Python kodunu calistirmaz.",
        "",
        "## 1. Dosya varligi ve SHA-256",
        "",
    ]

    if not TARGET.is_file():
        out += [
            f"**HATA:** `{TARGET}` bu klasorde bulunamadi.",
            "Bu betigi `gurkan_ai_hub_v7_3.py` dosyasinin bulundugu GURKAN_AI klasorunde calistirin.",
        ]
    else:
        target_text, target_encoding = read_text(TARGET)
        out += [fmt_file(TARGET), f"- Okuma kodlamasi: `{target_encoding}`", ""]

        # Bellek ici derleme: dosya calistirilmaz, pyc dosyasi yazilmaz.
        try:
            compile(target_text, str(TARGET), "exec")
            out.append("**Sozdizimi kontrolu:** PASS (compile() bellek icinde basarili)")
        except SyntaxError as exc:
            out.append(
                f"**Sozdizimi kontrolu:** FAIL - {exc.__class__.__name__}: "
                f"{exc.msg}; satir={exc.lineno}; sutun={exc.offset}"
            )
            if exc.text:
                out.append(f"- Hata satiri: `{exc.text.rstrip()}`")
        out.append("")

        out += ["## 2. Kritik satirlarin gercek icerigi", ""]
        for start, end in CONTEXT_RANGES:
            out += [f"### {start}-{end}. satirlar", "```text",
                    line_context(target_text, start, end), "```", ""]

        out += ["## 3. Hedef elif satirlarinin bulunmasi", ""]
        lines = target_text.splitlines()
        needles = (
            "WhatsApp & Müşteri İletişim Ajanı",
            "Sözleşme & Fatura Analiz Ajanı",
        )
        for needle in needles:
            hits = []
            for number, line in enumerate(lines, 1):
                if needle in line:
                    hits.append((number, len(line) - len(line.lstrip(" \t")), line))
            out.append(f"### `{needle}`")
            if not hits:
                out.append("- Bulunamadi.")
            else:
                for number, indent, line in hits:
                    out.append(
                        f"- Satir {number}; basindaki girinti karakteri sayisi: "
                        f"{indent}; icerik: `{line}`"
                    )
            out.append("")

    out += ["## 4. Yedek dosyalar", ""]
    backups = []
    seen = set()
    for pattern in BACKUP_PATTERNS:
        for path in cwd.glob(pattern):
            if path.is_file() and path.resolve() not in seen:
                backups.append(path)
                seen.add(path.resolve())
    backups.sort(key=lambda p: p.stat().st_mtime, reverse=True)

    if not backups:
        out.append("Bu klasorde `_backup_v7_3*.py` kalibina uyan yedek bulunamadi.")
    else:
        for backup in backups:
            out += [fmt_file(backup)]
            if TARGET.is_file():
                same = TARGET.read_bytes() == backup.read_bytes()
                out.append(f"- v7.3 ile byte-byte ayni mi?: **{'EVET' if same else 'HAYIR'}**")
            out.append("")

    out += ["## 5. v7.2 referans dosyasi", ""]
    if REFERENCE.is_file():
        out += [fmt_file(REFERENCE), ""]
        if TARGET.is_file():
            ref_text, ref_encoding = read_text(REFERENCE)
            target_text, target_encoding = read_text(TARGET)
            diff = list(difflib.unified_diff(
                ref_text.splitlines(),
                target_text.splitlines(),
                fromfile=REFERENCE.name,
                tofile=TARGET.name,
                lineterm=""
            ))
            out.append(f"- v7.2 okuma kodlamasi: `{ref_encoding}`")
            out.append(f"- v7.3 okuma kodlamasi: `{target_encoding}`")
            out.append("- Asagidaki fark yalnizca metin karsilastirmasidir; dogruluk garantisi degildir.")
            out += ["```diff", *(diff[:1200] if diff else ["(Metin farki yok.)"]), "```", ""]
    else:
        out.append(f"`{REFERENCE}` bulunamadi; v7.2 karsilastirmasi yapilamadi.")

    out += [
        "## 6. Guvenlik notlari",
        "",
        "- Bu rapor bir onarim yapmaz.",
        "- SHA-256 farki tek basina hangi dosyanin dogru oldugunu kanitlamaz.",
        "- Yedegin guvenilir sayilmasi icin dogru kaynak dosyadan, kopyalama sirasinda "
        "icerik degismeden olusturuldugu byte-byte dogrulanmalidir.",
        "- Satir numaralari degisebilir; onarim karari yalnizca satir numarasina dayandirilmamalidir.",
        "- `compile()` sozdizimini kontrol eder; uygulamanin calisma zamanindaki davranisini test etmez.",
        "- Bu rapora gore otomatik duzeltme yapmayin. Once bulgular incelenmelidir.",
        "",
    ]

    REPORT_DIR.mkdir(exist_ok=True)
    report_path = REPORT_DIR / f"v73_teshis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
    report_path.write_text("\n".join(out), encoding="utf-8")
    print("\n".join([
        "GURKAN AI v7.3 salt okunur teshis tamamlandi.",
        f"Rapor: {report_path}",
        "Kaynak .py dosyalari degistirilmedi; kod calistirilmadi."
    ]))


if __name__ == "__main__":
    main()
