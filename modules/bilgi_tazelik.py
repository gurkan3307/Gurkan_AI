"""Read-only freshness scanning and explicitly applied, backed-up note updates."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Optional


ONCELIKLI_KATEGORILER = ("mevzuat", "kvkk", "yazilim", "eticaret", "finans")
YEDEK_KLASORU = "GURKAN_AI_GUNCELLEME_YEDEK"
_REPARSE_POINT = 0x0400


def _is_linklike(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return path.is_symlink() or bool(getattr(info, "st_file_attributes", 0) & _REPARSE_POINT)


def _read_frontmatter(text: str) -> tuple[list[str], str, bool]:
    normalized = text.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        return [], normalized, False
    match = re.match(r"\A---\n(.*?)\n---(?:\n|\Z)", normalized, flags=re.DOTALL)
    if not match:
        return [], normalized, False
    return match.group(1).split("\n"), normalized[match.end():], True


def _frontmatter_fields(lines: list[str]) -> dict[str, str]:
    fields: dict[str, str] = {}
    for line in lines:
        match = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_-]*)\s*:\s*(.*?)\s*$", line)
        if match:
            fields[match.group(1).casefold()] = match.group(2).strip().strip("\"'")
    return fields


def _date_from_value(value: str) -> Optional[date]:
    value = value.strip().strip("\"'")
    try:
        if "T" in value or " " in value:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
        return date.fromisoformat(value[:10])
    except (ValueError, TypeError):
        return None


def _current_date(now: Optional[date | datetime]) -> date:
    if now is None:
        return datetime.now(timezone.utc).date()
    if isinstance(now, datetime):
        return now.date()
    return now


def md_notu_say(kasa: str | os.PathLike[str]) -> int:
    """Count Markdown notes without changing the vault."""
    root = Path(kasa).expanduser()
    if not root.is_dir():
        return 0
    count = 0
    for path in root.rglob("*.md"):
        if not _is_linklike(path) and path.is_file():
            count += 1
    return count


def bayat_notlari_bul(
    kasa: str | os.PathLike[str],
    gun: int = 90,
    *,
    now: Optional[date | datetime] = None,
) -> list[dict[str, Any]]:
    """Return old and priority-category Markdown notes, ordered by category priority."""
    if isinstance(gun, bool) or not isinstance(gun, int) or gun < 0:
        raise ValueError("gun sıfır veya daha büyük bir tam sayı olmalıdır.")
    root = Path(kasa).expanduser()
    if not root.is_dir():
        return []
    root = root.resolve(strict=True)
    today = _current_date(now)
    category_rank = {name: index for index, name in enumerate(ONCELIKLI_KATEGORILER)}
    notes: list[dict[str, Any]] = []

    for path in root.rglob("*.md"):
        if _is_linklike(path) or not path.is_file():
            continue
        try:
            resolved = path.resolve(strict=True)
            if not resolved.is_relative_to(root):
                continue
            text = path.read_text(encoding="utf-8")
            lines, _, has_frontmatter = _read_frontmatter(text)
            fields = _frontmatter_fields(lines) if has_frontmatter else {}
            last_date = next(
                (_date_from_value(fields[key]) for key in ("guncelleme_tarihi", "tarih") if fields.get(key) and _date_from_value(fields[key])),
                None,
            )
            if last_date is None:
                last_date = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).date()
            age_days = max(0, (today - last_date).days)
            search_text = " ".join(
                [path.relative_to(root).as_posix(), path.stem, fields.get("kategori", "")]
            ).casefold().replace("ı", "i")
            search_text = re.sub(r"[^a-z0-9]", "", search_text)
            category = next((name for name in ONCELIKLI_KATEGORILER if name in search_text), "")
            priority = category in category_rank
            if age_days <= gun and not priority:
                continue
            notes.append({
                "path": str(resolved),
                "relative_path": path.relative_to(root).as_posix(),
                "last_updated": last_date.isoformat(),
                "age_days": age_days,
                "category": category or "genel",
                "priority": priority,
            })
        except (OSError, UnicodeError):
            continue

    notes.sort(key=lambda item: (
        category_rank.get(item["category"], len(category_rank)),
        -item["age_days"],
        item["relative_path"].casefold(),
    ))
    return notes


def _updated_document(old_text: str, new_content: Optional[str], today: date) -> tuple[str, int]:
    old_lines, old_body, had_frontmatter = _read_frontmatter(old_text)
    fields = _frontmatter_fields(old_lines)
    try:
        revision = max(0, int(fields.get("revizyon", "0"))) + 1
    except ValueError:
        revision = 1

    retained = [
        line for line in old_lines
        if not re.match(r"^\s*(guncelleme_tarihi|revizyon)\s*:", line, flags=re.IGNORECASE)
    ]
    retained.extend([f"guncelleme_tarihi: {today.isoformat()}", f"revizyon: {revision}"])
    body = old_body if new_content is None else _read_frontmatter(new_content)[1]
    body = body.lstrip("\n")
    separator = "\n" if body else ""
    document = "---\n" + "\n".join(retained) + "\n---\n" + separator + body
    return document, revision


def _safe_note_path(note_path: str | os.PathLike[str], izinli_kok: str | os.PathLike[str]) -> tuple[Path, Path, Path]:
    root = Path(izinli_kok).expanduser().resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError(f"İzinli kök bir klasör değil: {root}")
    supplied = Path(note_path).expanduser()
    candidate = supplied if supplied.is_absolute() else root / supplied
    if not candidate.exists() or not candidate.is_file() or candidate.suffix.casefold() != ".md":
        raise FileNotFoundError(f"Markdown notu bulunamadı: {candidate}")
    if _is_linklike(candidate):
        raise ValueError("Symlink/reparse point not güncellenemez.")
    resolved = candidate.resolve(strict=True)
    if not resolved.is_relative_to(root):
        raise ValueError("Not izinli kökün dışında.")
    for parent in candidate.parents:
        if parent == root:
            break
        if parent.is_relative_to(root) and _is_linklike(parent):
            raise ValueError("Not yolu symlink/reparse point içeriyor.")
    return root, resolved, resolved.relative_to(root)


def notu_guvenli_guncelle(
    not_yolu: str | os.PathLike[str],
    yeni_icerik: Optional[str],
    *,
    izinli_kok: str | os.PathLike[str],
    dry_run: bool = True,
    now: Optional[date | datetime] = None,
) -> dict[str, Any]:
    """Preview or apply one note refresh after timestamped backup under allowed root."""
    root, target, relative = _safe_note_path(not_yolu, izinli_kok)
    old_text = target.read_text(encoding="utf-8")
    today = _current_date(now)
    preview, revision = _updated_document(old_text, yeni_icerik, today)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    backup_root = root / YEDEK_KLASORU
    backup_path = backup_root / relative.parent / f"{relative.stem}_{stamp}{relative.suffix}"
    report: dict[str, Any] = {
        "path": str(target), "backup_path": str(backup_path), "dry_run": bool(dry_run),
        "updated": False, "revision": revision, "preview": preview,
    }
    if dry_run:
        return report

    if _is_linklike(backup_root):
        raise ValueError("Yedek klasörü symlink/reparse point olamaz.")
    backup_path.parent.mkdir(parents=True, exist_ok=True)
    if not backup_path.parent.resolve(strict=True).is_relative_to(root):
        raise ValueError("Yedek yolu izinli kökün dışına çıkıyor.")
    shutil.copy2(target, backup_path)

    temporary_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", dir=target.parent, suffix=".tmp", delete=False) as stream:
            temporary_path = Path(stream.name)
            stream.write(preview)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_path, target)
    except Exception:
        if temporary_path and temporary_path.exists():
            temporary_path.unlink()
        raise
    report["updated"] = True
    return report


def zamanlayici_komutu_uret(
    script_yolu: str | os.PathLike[str],
    kasa: str | os.PathLike[str],
    *,
    siklik: str = "haftalik",
    gun: int = 90,
    limit: int = 20,
    gorev_adi: str = "GURKAN_AI_BilgiTazelik",
) -> str:
    """Build (but never execute) a Windows schtasks command for weekly/monthly runs."""
    frequency = siklik.strip().casefold().replace("ı", "i")
    if frequency not in {"haftalik", "aylik", "weekly", "monthly"}:
        raise ValueError("siklik haftalik veya aylik olmalıdır.")
    if gun < 0 or limit < 1:
        raise ValueError("gun sıfır+, limit pozitif olmalıdır.")
    schedule = "WEEKLY" if frequency in {"haftalik", "weekly"} else "MONTHLY"
    schedule_arg = "/D SUN" if schedule == "WEEKLY" else "/D 1"
    task_name = re.sub(r"[^A-Za-z0-9_-]", "_", gorev_adi)
    python_command = subprocess.list2cmdline([
        sys.executable, str(Path(script_yolu).resolve()), "--kasa", str(Path(kasa).resolve()),
        "--gun", str(gun), "--limit", str(limit), "--apply",
    ])
    return f'schtasks /Create /TN "{task_name}" /SC {schedule} {schedule_arg} /ST 03:00 /TR "{python_command}" /F'
