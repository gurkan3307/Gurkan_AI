"""GURKAN AI v8.0 SaaS tenant workspaces, subscription quotas, and consent state.

The module uses only Python's standard library and stores each tenant's SQLite
state in that tenant's isolated directory. Pass ``base_dir`` explicitly in tests.
"""
from __future__ import annotations

import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from modules.kvkk_uyum import riza_kaydet, tenant_verisi_imha_et


DEFAULT_BASE_DIR = Path(__file__).resolve().parent.parent / "saas_tenants"
PAKETLER = {
    "Starter": {"kredi": 100},
    "Pro": {"kredi": 1000},
    "Kurumsal": {"kredi": 10000},
}
_TENANT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_REPARSE_POINT = 0x0400


class KotaAsildiError(RuntimeError):
    """Tenant'ın kalan abonelik kredisi yetersiz."""


def _validate_tenant_id(tenant_id: str) -> str:
    if not isinstance(tenant_id, str) or ".." in tenant_id or not _TENANT_ID_RE.fullmatch(tenant_id):
        raise ValueError("tenant_id yalnızca harf, rakam, tire ve alt çizgi içermelidir; '..' yasaktır.")
    return tenant_id


def _is_linklike(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return path.is_symlink() or bool(getattr(info, "st_file_attributes", 0) & _REPARSE_POINT)


def _paths(tenant_id: str, base_dir: str | os.PathLike[str]) -> tuple[Path, Path]:
    safe_id = _validate_tenant_id(tenant_id)
    base_input = Path(base_dir).expanduser()
    base_input.mkdir(parents=True, exist_ok=True)
    base = base_input.resolve(strict=True)
    if not base.is_dir():
        raise NotADirectoryError(f"Tenant kökü bir dizin değil: {base}")
    tenant = base / safe_id
    if _is_linklike(tenant):
        raise ValueError("Tenant çalışma dizini symlink/reparse point olamaz.")
    resolved = tenant.resolve(strict=False)
    if resolved.parent != base:
        raise ValueError("Tenant yolu izinli kök dizinin dışına çıkıyor.")
    return base, tenant


def _database_path(tenant_id: str, base_dir: str | os.PathLike[str]) -> Path:
    _, tenant = _paths(tenant_id, base_dir)
    if not tenant.exists() or not tenant.is_dir() or tenant.resolve(strict=True).parent != tenant.parent:
        raise FileNotFoundError(f"Tenant bulunamadı: {tenant_id}")
    path = tenant / "tenant.sqlite3"
    if _is_linklike(path):
        raise ValueError("Tenant veritabanı symlink/reparse point olamaz.")
    return path


def _connect(tenant_id: str, base_dir: str | os.PathLike[str]) -> sqlite3.Connection:
    connection = sqlite3.connect(_database_path(tenant_id, base_dir), timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


@contextmanager
def _managed_connection(tenant_id: str, base_dir: str | os.PathLike[str]):
    connection = _connect(tenant_id, base_dir)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def tenant_olustur(
    tenant_id: str,
    paket: str = "Starter",
    *,
    base_dir: str | os.PathLike[str] = DEFAULT_BASE_DIR,
) -> dict[str, Any]:
    """Create a tenant's isolated directory and initialize its package quota."""
    _validate_tenant_id(tenant_id)
    if paket not in PAKETLER:
        raise ValueError(f"Bilinmeyen paket: {paket}. Paketler: {', '.join(PAKETLER)}")
    _, directory = _paths(tenant_id, base_dir)
    created = not directory.exists()
    directory.mkdir(mode=0o700, exist_ok=True)
    if _is_linklike(directory) or directory.resolve(strict=True).parent != directory.parent:
        raise ValueError("Tenant dizini izinli kök içinde güvenli değil.")
    db_path = directory / "tenant.sqlite3"
    if _is_linklike(db_path):
        raise ValueError("Tenant veritabanı symlink/reparse point olamaz.")
    now = datetime.now(timezone.utc).isoformat()
    connection = sqlite3.connect(db_path, timeout=10)
    try:
        with connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS subscription ("
                "singleton INTEGER PRIMARY KEY CHECK (singleton = 1), package TEXT NOT NULL, "
                "credits_total INTEGER NOT NULL, credits_used INTEGER NOT NULL DEFAULT 0, created_utc TEXT NOT NULL)"
            )
            connection.execute(
                "CREATE TABLE IF NOT EXISTS consents ("
                "kind TEXT PRIMARY KEY, accepted INTEGER NOT NULL, document_version TEXT NOT NULL, updated_utc TEXT NOT NULL)"
            )
            connection.execute(
                "INSERT OR IGNORE INTO subscription(singleton, package, credits_total, credits_used, created_utc) "
                "VALUES (1, ?, ?, 0, ?)",
                (paket, PAKETLER[paket]["kredi"], now),
            )
    finally:
        connection.close()
    summary = plan_ozeti(tenant_id, base_dir=base_dir)
    summary["created"] = created
    summary["directory"] = str(directory)
    return summary


def kota_kontrol(
    tenant_id: str,
    kredi: int = 1,
    *,
    base_dir: str | os.PathLike[str] = DEFAULT_BASE_DIR,
) -> dict[str, Any]:
    """Return whether the tenant can spend the requested number of credits."""
    if isinstance(kredi, bool) or not isinstance(kredi, int) or kredi < 1:
        raise ValueError("kredi pozitif bir tam sayı olmalıdır.")
    with _managed_connection(tenant_id, base_dir) as connection:
        row = connection.execute("SELECT package, credits_total, credits_used FROM subscription WHERE singleton=1").fetchone()
    if row is None:
        raise FileNotFoundError(f"Tenant abonelik kaydı bulunamadı: {tenant_id}")
    remaining = int(row["credits_total"]) - int(row["credits_used"])
    return {
        "tenant_id": tenant_id, "paket": row["package"], "izin_var": remaining >= kredi,
        "kalan_kredi": remaining, "istenen_kredi": kredi,
    }


def kullanim_kaydet(
    tenant_id: str,
    kredi: int = 1,
    *,
    base_dir: str | os.PathLike[str] = DEFAULT_BASE_DIR,
) -> dict[str, Any]:
    """Atomically debit credits or raise ``KotaAsildiError`` without overdraft."""
    if isinstance(kredi, bool) or not isinstance(kredi, int) or kredi < 1:
        raise ValueError("kredi pozitif bir tam sayı olmalıdır.")
    with _managed_connection(tenant_id, base_dir) as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute("SELECT package, credits_total, credits_used FROM subscription WHERE singleton=1").fetchone()
        if row is None:
            raise FileNotFoundError(f"Tenant abonelik kaydı bulunamadı: {tenant_id}")
        remaining = int(row["credits_total"]) - int(row["credits_used"])
        if remaining < kredi:
            raise KotaAsildiError(f"Kota yetersiz: {remaining} kredi kaldı, {kredi} istendi.")
        connection.execute("UPDATE subscription SET credits_used=credits_used+? WHERE singleton=1", (kredi,))
        new_remaining = remaining - kredi
    return {"tenant_id": tenant_id, "paket": row["package"], "harcanan": kredi, "kalan_kredi": new_remaining}


def kredi_iade_et(
    tenant_id: str,
    adet: int = 1,
    *,
    base_dir: str | os.PathLike[str] = DEFAULT_BASE_DIR,
) -> dict[str, Any]:
    """Atomik biçimde daha önce kullanılmış krediyi iade eder; paketin üstüne çıkmaz."""
    if isinstance(adet, bool) or not isinstance(adet, int) or adet < 1:
        raise ValueError("adet pozitif bir tam sayı olmalıdır.")
    with _managed_connection(tenant_id, base_dir) as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute("SELECT package, credits_total, credits_used FROM subscription WHERE singleton=1").fetchone()
        if row is None:
            raise FileNotFoundError(f"Tenant abonelik kaydı bulunamadı: {tenant_id}")
        refunded = min(adet, int(row["credits_used"]))
        connection.execute("UPDATE subscription SET credits_used=credits_used-? WHERE singleton=1", (refunded,))
        remaining = int(row["credits_total"]) - int(row["credits_used"]) + refunded
    return {
        "tenant_id": tenant_id, "paket": row["package"], "iade_edilen": refunded,
        "kalan_kredi": remaining,
    }


def plan_ozeti(
    tenant_id: str,
    *,
    base_dir: str | os.PathLike[str] = DEFAULT_BASE_DIR,
) -> dict[str, Any]:
    """Return package quota, usage, and the latest separate consent states."""
    with _managed_connection(tenant_id, base_dir) as connection:
        row = connection.execute("SELECT package, credits_total, credits_used, created_utc FROM subscription WHERE singleton=1").fetchone()
        consent_rows = connection.execute("SELECT kind, accepted, document_version, updated_utc FROM consents").fetchall()
    if row is None:
        raise FileNotFoundError(f"Tenant abonelik kaydı bulunamadı: {tenant_id}")
    consents = {
        item["kind"]: {
            "accepted": bool(item["accepted"]),
            "document_version": item["document_version"],
            "updated_utc": item["updated_utc"],
        }
        for item in consent_rows
    }
    return {
        "tenant_id": tenant_id, "paket": row["package"], "kredi_toplam": int(row["credits_total"]),
        "kredi_kullanilan": int(row["credits_used"]),
        "kredi_kalan": int(row["credits_total"]) - int(row["credits_used"]),
        "olusturulma_utc": row["created_utc"], "rizalar": consents,
    }


def tenant_rizalarini_guncelle(
    tenant_id: str,
    *,
    aydinlatma_onaylandi: bool,
    acik_riza_onaylandi: bool,
    belge_versiyonu: str = "v1",
    base_dir: str | os.PathLike[str] = DEFAULT_BASE_DIR,
) -> dict[str, Any]:
    """Record notice acknowledgment and explicit consent as separate events."""
    if not isinstance(aydinlatma_onaylandi, bool) or not isinstance(acik_riza_onaylandi, bool):
        raise TypeError("Rıza durumları bool olmalıdır.")
    records = (
        ("aydinlatma_metni", aydinlatma_onaylandi),
        ("acik_riza", acik_riza_onaylandi),
    )
    now = datetime.now(timezone.utc).isoformat()
    with _managed_connection(tenant_id, base_dir) as connection:
        for kind, accepted in records:
            riza_kaydet(
                tenant_id, kind, belge_versiyonu, base_dir=base_dir, alindi=accepted
            )
            connection.execute(
                "INSERT INTO consents(kind, accepted, document_version, updated_utc) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(kind) DO UPDATE SET accepted=excluded.accepted, "
                "document_version=excluded.document_version, updated_utc=excluded.updated_utc",
                (kind, int(accepted), belge_versiyonu, now),
            )
    return plan_ozeti(tenant_id, base_dir=base_dir)["rizalar"]


def tenant_hesabini_imha_et(
    tenant_id: str,
    *,
    base_dir: str | os.PathLike[str] = DEFAULT_BASE_DIR,
) -> dict[str, Any]:
    """Safely remove only the tenant directory beneath the explicitly allowed root."""
    result = tenant_verisi_imha_et(tenant_id, base_dir)
    result["account_imha_edildi"] = bool(result.get("deleted"))
    return result
