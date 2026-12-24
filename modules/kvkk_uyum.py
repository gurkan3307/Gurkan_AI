"""Standart kütüphane ile KVKK teknik koruma yardımcıları.

Bu modül teknik kontroller ve kayıt araçları sağlar; tek başına hukuki uyum
veya KVKK kapsamında yeterlilik beyanı oluşturmaz.
"""
from __future__ import annotations

import json
import hashlib
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


_PATTERNS = {
    "IBAN": re.compile(r"(?<![A-Za-z0-9])TR(?:[\s-]*\d){24}(?![A-Za-z0-9])", re.IGNORECASE),
    "KART": re.compile(r"(?<!\d)(?:\d[ -]?){15}\d(?!\d)"),
    "TELEFON": re.compile(r"(?<!\w)(?:(?:\+90|0090)[ .()-]*|0)?5\d{2}(?:[ .()-]*\d){7}(?!\d)"),
    "EPOSTA": re.compile(r"(?<![\w.+-])[A-Z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?(?:\.[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?)+", re.IGNORECASE),
    "TCKN": re.compile(r"(?<!\d)[1-9]\d{10}(?!\d)"),
}
_TENANT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
_FILE_ATTRIBUTE_REPARSE_POINT = 0x0400


def _is_linklike(path: Path) -> bool:
    """Symlink ve Windows reparse point/junction hedeflerini reddeder."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return path.is_symlink() or bool(getattr(info, "st_file_attributes", 0) & _FILE_ATTRIBUTE_REPARSE_POINT)


def _valid_tckn(value: str) -> bool:
    if len(value) != 11 or not value.isdigit() or value[0] == "0":
        return False
    digits = [int(char) for char in value]
    tenth = ((sum(digits[0:9:2]) * 7) - sum(digits[1:8:2])) % 10
    eleventh = sum(digits[:10]) % 10
    return digits[9] == tenth and digits[10] == eleventh


def _valid_tr_iban(value: str) -> bool:
    compact = re.sub(r"[\s-]", "", value).upper()
    if not re.fullmatch(r"TR\d{24}", compact):
        return False
    rearranged = compact[4:] + compact[:4]
    remainder = 0
    for char in rearranged:
        digits = char if char.isdigit() else str(ord(char) - 55)
        for digit in digits:
            remainder = (remainder * 10 + int(digit)) % 97
    return remainder == 1


def maskele(metin: str) -> tuple[str, dict[str, str]]:
    """PII'yi deterministik ve geri çözülebilir tür bazlı yer tutucularla değiştirir."""
    if not isinstance(metin, str):
        raise TypeError("metin str olmalıdır.")
    mapping: dict[str, str] = {}
    by_value: dict[tuple[str, str], str] = {}
    counters = {kind: 0 for kind in _PATTERNS}
    masked = metin

    for kind, pattern in _PATTERNS.items():
        def replace(match: re.Match[str]) -> str:
            value = match.group(0)
            if kind == "TCKN" and not _valid_tckn(value):
                return value
            if kind == "IBAN" and not _valid_tr_iban(value):
                return value
            key = (kind, value)
            if key not in by_value:
                counters[kind] += 1
                token = f"[{kind}_{counters[kind]}]"
                by_value[key] = token
                mapping[token] = value
            return by_value[key]

        masked = pattern.sub(replace, masked)
    return masked, mapping


def geri_coz(metin: str, eslestirme: dict[str, str]) -> str:
    """``maskele`` tarafından dönen eşleştirmeyle yer tutucuları geri koyar."""
    if not isinstance(metin, str) or not isinstance(eslestirme, dict):
        raise TypeError("metin str, eslestirme dict olmalıdır.")
    result = metin
    for token in sorted(eslestirme, key=len, reverse=True):
        if not isinstance(token, str) or not isinstance(eslestirme[token], str):
            raise TypeError("Eşleştirme anahtar ve değerleri str olmalıdır.")
        result = result.replace(token, eslestirme[token])
    return result


def _safe_text(value: Any, limit: int = 160) -> str:
    """Denetim alanlarını PII maskesinden geçirip tek satır, sınırlı metne indirger."""
    text = str(value).replace("\r", " ").replace("\n", " ")[:limit]
    return maskele(text)[0]


def _base_and_tenant(tenant_id: str, base_dir: str | os.PathLike[str]) -> tuple[Path, Path]:
    if not isinstance(tenant_id, str) or not _TENANT_RE.fullmatch(tenant_id) or tenant_id in {".", ".."}:
        raise ValueError("tenant_id güvenli bir tekil dizin adı olmalıdır.")
    base = Path(base_dir).expanduser().resolve(strict=True)
    if not base.is_dir():
        raise NotADirectoryError(f"İzinli kök dizin değil: {base}")
    tenant = base / tenant_id
    if _is_linklike(tenant):
        raise ValueError("Tenant yolu symlink veya reparse point olamaz.")
    resolved = tenant.resolve(strict=False)
    if resolved.parent != base or resolved == base:
        raise ValueError("Tenant yolu izinli kökün dışına çıkıyor.")
    return base, tenant


def _append_record(
    tenant_id: str,
    *,
    islem_turu: str,
    belge_versiyonu: str,
    base_dir: str | os.PathLike[str],
    riza: bool | None = None,
) -> dict[str, Any]:
    base, tenant = _base_and_tenant(tenant_id, base_dir)
    if not tenant.exists():
        tenant.mkdir(mode=0o700)
    if _is_linklike(tenant) or not tenant.is_dir() or tenant.resolve(strict=True).parent != base:
        raise ValueError("Tenant dizini güvenli değil.")
    log_path = tenant / "kvkk_audit.jsonl"
    if _is_linklike(log_path):
        raise ValueError("Denetim dosyası symlink veya reparse point olamaz.")
    record: dict[str, Any] = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "tenant_ref": hashlib.sha256(tenant_id.encode("utf-8")).hexdigest()[:16],
        "document_version": _safe_text(belge_versiyonu),
        "operation": _safe_text(islem_turu),
    }
    if riza is not None:
        record["consent"] = bool(riza)
    encoded = (json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(log_path, flags, 0o600)
    try:
        with os.fdopen(descriptor, "ab") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        # fdopen owns/closes the descriptor after it succeeds.
        raise
    return record


def riza_kaydet(
    tenant_id: str,
    riza_turu: str,
    belge_versiyonu: str,
    *,
    base_dir: str | os.PathLike[str],
    alindi: bool = True,
) -> dict[str, Any]:
    """Rıza olayını PII maskeli, append-only JSONL denetim günlüğüne ekler."""
    return _append_record(
        tenant_id, islem_turu=f"riza:{riza_turu}", belge_versiyonu=belge_versiyonu,
        base_dir=base_dir, riza=alindi,
    )


def denetim_logla(
    tenant_id: str,
    islem_turu: str,
    belge_versiyonu: str,
    *,
    base_dir: str | os.PathLike[str],
) -> dict[str, Any]:
    """PII içermeyen işlem metadata'sını JSONL dosyasına append eder."""
    return _append_record(tenant_id, islem_turu=islem_turu, belge_versiyonu=belge_versiyonu, base_dir=base_dir)


def _contains_symlink(directory: Path) -> bool:
    with os.scandir(directory) as entries:
        for entry in entries:
            entry_path = Path(entry.path)
            if _is_linklike(entry_path):
                return True
            if entry.is_dir(follow_symlinks=False) and _contains_symlink(entry_path):
                return True
    return False


def tenant_verisi_imha_et(tenant_id: str, base_dir: str | os.PathLike[str]) -> dict[str, Any]:
    """Yalnızca izinli kök altındaki tenant dizinini güvenli biçimde siler."""
    base, tenant = _base_and_tenant(tenant_id, base_dir)
    summary: dict[str, Any] = {"tenant_id": tenant_id, "deleted": False, "files_deleted": 0, "bytes_deleted": 0}
    if not tenant.exists():
        summary["reason"] = "tenant_not_found"
        return summary
    if _is_linklike(tenant) or not tenant.is_dir() or tenant.resolve(strict=True).parent != base:
        raise ValueError("Tenant dizini izinli kök içinde güvenli bir dizin değil.")
    if _contains_symlink(tenant):
        raise ValueError("Tenant dizini symlink içeriyor; güvenli imha için işlem durduruldu.")
    for file_path in tenant.rglob("*"):
        if file_path.is_file():
            summary["files_deleted"] += 1
            try:
                summary["bytes_deleted"] += file_path.stat().st_size
            except OSError:
                pass
    shutil.rmtree(tenant)
    summary["deleted"] = True
    return summary


def uyum_raporu_uret(calisma_modu: str) -> dict[str, Any]:
    """Yerel proxy/dış API kipine göre teknik korumaları ve Md. 9 değerlendirmesini raporlar."""
    mode = str(calisma_modu).strip().casefold().replace("ı", "i")
    local = mode in {"yerel", "yerel proxy", "local", "local proxy", "proxy"}
    if local:
        md9 = "Yerel proxy seçili. Veri aktarımı yine de yapılandırma ve altyapı düzeyinde ayrıca doğrulanmalıdır."
    else:
        md9 = "Dış API kullanımı yurt dışına aktarım içerebilir; KVKK Md. 9 aktarım şartları ve uygun güvenceler ayrıca değerlendirilmelidir."
    return {
        "calisma_modu": "yerel_proxy" if local else "dis_api",
        "kvkk_md_9_uyarisi": md9,
        "aktif_korumalar": ["PII maskeleme (çağıran tarafından etkinleştirildiğinde)", "PII içermeyen JSONL denetim kaydı", "tenant kökü sınırlandırmalı imha"],
        "hukuki_uyum_beyani": False,
    }
