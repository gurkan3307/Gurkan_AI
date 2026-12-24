#!/usr/bin/env python
# GURKAN AI v7.3 - Conservative indentation repair
# Creates and verifies a byte-for-byte backup, repairs only the appended
# Module 6 + Module 7 block, compiles the candidate, then replaces v7.3.
# It never executes the Streamlit application.

from pathlib import Path
from datetime import datetime
import hashlib
import os
import shutil
import sys
import tempfile

TARGET_NAME = "gurkan_ai_hub_v7_3.py"
MODULE6_MARKER = "# MODÜL 6: WHATSAPP & MÜŞTERİ İLETİŞİM Ajanı"
MODULE7_MARKER = "# MODÜL 7: SÖZLEŞME & FATURA ANALİZ Ajanı"
MAIN_GUARD = 'if __name__ == "__main__":'
MODULE6_ELIF = 'elif modül == "6️⃣ WhatsApp & Müşteri İletişim Ajanı":'
MODULE7_ELIF = 'elif modül == "7️⃣ Sözleşme & Fatura Analiz Ajanı":'

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def stop(message: str, code: int = 1) -> None:
    print(f"\n[İPTAL] {message}")
    raise SystemExit(code)

def main() -> None:
    target = Path(__file__).resolve().parent / TARGET_NAME
    if not target.is_file():
        stop(f"{TARGET_NAME} bulunamadı. Betiği GURKAN_AI klasörüne koy.")

    original_bytes = target.read_bytes()
    try:
        source = original_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        stop(f"Dosya UTF-8 olarak okunamadı: {exc}")

    lines = source.splitlines(keepends=True)
    plain = [line.rstrip("\r\n") for line in lines]

    def norm(value: str) -> str:
        # Normalize Turkish dotted/dotless I and case differences for headings only.
        return (value.casefold()
                .replace("ı", "i")
                .replace("i̇", "i"))

    m6_markers = [
        i for i, line in enumerate(plain)
        if "modül 6:" in norm(line) and "whatsapp" in norm(line)
    ]
    m7_markers = [
        i for i, line in enumerate(plain)
        if "modül 7:" in norm(line) and "sözleşme" in norm(line)
    ]
    guards = [
        i for i, line in enumerate(plain)
        if line.strip().startswith("if __name__") and "__main__" in line
    ]

    if len(m6_markers) != 1 or len(m7_markers) != 1 or len(guards) != 1:
        stop(
            "Beklenen modül işaretçileri veya tek main guard bulunamadı. "
            "Dosya değiştirilmedi. Raporu geliştiriciye gönder."
        )

    start = m6_markers[0]
    end = guards[0]
    if not (start < m7_markers[0] < end):
        stop("Modül 6, Modül 7 ve main guard sırası beklenenden farklı. Dosya değiştirilmedi.")

    block = plain[start:end]
    m6_elif_hits = [
        i for i, line in enumerate(block)
        if line.strip().startswith("elif modül ==") and "whatsapp" in norm(line)
    ]
    m7_elif_hits = [
        i for i, line in enumerate(block)
        if line.strip().startswith("elif modül ==") and "sözleşme" in norm(line)
    ]
    if len(m6_elif_hits) != 1 or len(m7_elif_hits) != 1:
        stop("Modül 6/7 elif satırları tam olarak birer kez bulunamadı. Dosya değiştirilmedi.")

    # Both appended module blocks are shifted one indentation level left.
    # Add exactly four spaces to every non-empty line from the Module 6
    # heading through the line immediately before the main guard.
    repaired_lines = list(lines)
    for i in range(start, end):
        if plain[i].strip():
            repaired_lines[i] = "    " + lines[i]

    candidate_text = "".join(repaired_lines)

    # Confirm the intended two elif statements are now at 4 spaces.
    candidate_plain = [line.rstrip("\r\n") for line in candidate_text.splitlines()]
    if not candidate_plain[start + m6_elif_hits[0]].startswith("    elif modül =="):
        stop("Modül 6 girinti doğrulaması başarısız. Dosya değiştirilmedi.")
    if not candidate_plain[start + m7_elif_hits[0]].startswith("    elif modül =="):
        stop("Modül 7 girinti doğrulaması başarısız. Dosya değiştirilmedi.")

    # Preserve the UTF-8 BOM if the original had one.
    bom = b"\xef\xbb\xbf" if original_bytes.startswith(b"\xef\xbb\xbf") else b""
    candidate_bytes = bom + candidate_text.encode("utf-8")

    try:
        compile(candidate_text, str(target), "exec")
    except SyntaxError as exc:
        stop(
            f"Düzeltilmiş aday dosya derleme kontrolünden geçmedi: "
            f"{exc.msg} (satır {exc.lineno}). Orijinal dosya korunuyor."
        )

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = target.with_name(f"_backup_v7_3_pre_indent_fix_{stamp}.py")
    shutil.copy2(target, backup)

    if backup.read_bytes() != original_bytes or sha256(backup.read_bytes()) != sha256(original_bytes):
        try:
            backup.unlink(missing_ok=True)
        except Exception:
            pass
        stop("Yedek birebir doğrulanamadı. Orijinal dosya değiştirilmedi.")

    temp_path = None
    try:
        fd, temp_name = tempfile.mkstemp(
            prefix="gurkan_ai_v7_3_candidate_",
            suffix=".py",
            dir=str(target.parent)
        )
        temp_path = Path(temp_name)
        with os.fdopen(fd, "wb") as handle:
            handle.write(candidate_bytes)
            handle.flush()
            os.fsync(handle.fileno())

        # Verify the temporary file itself before replacing the original.
        temp_bytes = temp_path.read_bytes()
        if temp_bytes != candidate_bytes:
            stop("Geçici aday dosya doğrulaması başarısız. Orijinal dosya korunuyor.")

        compile(temp_bytes.decode("utf-8-sig"), str(target), "exec")
        os.replace(temp_path, target)
        temp_path = None

        final_bytes = target.read_bytes()
        if sha256(final_bytes) != sha256(candidate_bytes):
            # Restore exact original from the verified backup.
            shutil.copy2(backup, target)
            stop("Son SHA-256 kontrolü başarısız; orijinal dosya yedekten geri yüklendi.")

        compile(final_bytes.decode("utf-8-sig"), str(target), "exec")

    except SystemExit:
        raise
    except Exception as exc:
        if temp_path and temp_path.exists():
            temp_path.unlink(missing_ok=True)
        # If replacement happened and a later step failed, restore backup.
        if backup.exists():
            try:
                if target.exists() and target.read_bytes() != original_bytes:
                    shutil.copy2(backup, target)
            except Exception:
                pass
        stop(f"Onarım sırasında hata: {exc}. Geri yükleme denendi.")

    print("\n" + "=" * 64)
    print("GURKAN AI v7.3 - GİRİNTİ ONARIMI BAŞARILI")
    print("=" * 64)
    print(f"Dosya: {target}")
    print(f"Yedek: {backup}")
    print(f"Orijinal SHA-256: {sha256(original_bytes)}")
    print(f"Yedek SHA-256:    {sha256(backup.read_bytes())}")
    print(f"Yeni SHA-256:     {sha256(target.read_bytes())}")
    print("Düzeltilen alan: Modül 6 ve Modül 7 ek bloğuna 4 boşluk.")
    print("Kontrol: Python compile() BAŞARILI.")
    print("\nÖNEMLİ: Uygulama çalıştırılmadı. Streamlit henüz başlatılmadı.")
    print("Sonraki adım: CMD'de ayrıca `python -m py_compile gurkan_ai_hub_v7_3.py` çalıştır.")

if __name__ == "__main__":
    main()
