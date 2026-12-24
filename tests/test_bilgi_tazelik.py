"""Freshness and backup update tests; every filesystem fixture lives under tmp_path."""
from __future__ import annotations

import ast
import json
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modules.bilgi_tazelik import (  # noqa: E402
    YEDEK_KLASORU,
    bayat_notlari_bul,
    notu_guvenli_guncelle,
    zamanlayici_komutu_uret,
)
import gurkan_ai_bilgi_guncelle_v8_0 as cli  # noqa: E402


def _write_note(path: Path, text: str, mtime: float | None = None) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if mtime is not None:
        os.utime(path, (mtime, mtime))
    return path


def test_stale_notes_use_frontmatter_or_file_mtime(tmp_path):
    vault = tmp_path / "vault"
    _write_note(vault / "old-frontmatter.md", "---\ntarih: 2024-01-01\n---\nold")
    _write_note(vault / "fresh-frontmatter.md", "---\ntarih: 2026-12-20\n---\nfresh")
    fallback = _write_note(vault / "mtime-old.md", "no yaml here")
    timestamp = datetime(2024, 1, 1, tzinfo=timezone.utc).timestamp()
    os.utime(fallback, (timestamp, timestamp))

    found = bayat_notlari_bul(vault, gun=90, now=date(2026, 12, 23))
    paths = {item["relative_path"] for item in found}
    assert paths == {"old-frontmatter.md", "mtime-old.md"}


def test_priority_categories_sort_ahead_in_defined_order_even_when_fresh(tmp_path):
    vault = tmp_path / "vault"
    categories = ["finans", "eticaret", "yazilim", "kvkk", "mevzuat"]
    for category in categories:
        _write_note(
            vault / f"{category}.md",
            f"---\nkategori: {category}\nguncelleme_tarihi: 2026-12-22\n---\nFresh note",
        )
    _write_note(vault / "old-general.md", "---\ntarih: 2024-01-01\n---\nOld note")

    found = bayat_notlari_bul(vault, gun=90, now=date(2026, 12, 23))
    assert [item["category"] for item in found] == ["mevzuat", "kvkk", "yazilim", "eticaret", "finans", "genel"]
    assert all(item["priority"] for item in found[:-1])


def test_dry_run_preview_does_not_write_or_create_backup(tmp_path):
    vault = tmp_path / "vault"
    note = _write_note(vault / "note.md", "---\ntarih: 2020-01-01\nrevizyon: 2\n---\nOriginal body")
    original = note.read_bytes()

    result = notu_guvenli_guncelle(
        note, "Refreshed body", izinli_kok=vault, dry_run=True, now=date(2026, 12, 23)
    )

    assert result["updated"] is False
    assert "guncelleme_tarihi: 2026-12-23" in result["preview"]
    assert "revizyon: 3" in result["preview"]
    assert note.read_bytes() == original
    assert not (vault / YEDEK_KLASORU).exists()


def test_apply_creates_timestamped_backup_and_increments_yaml_revision(tmp_path):
    vault = tmp_path / "vault"
    note = _write_note(
        vault / "mevzuat" / "note.md",
        "---\nkategori: mevzuat\ntarih: 2020-01-01\nrevizyon: 4\n---\nOriginal body\n",
    )
    old_content = note.read_text(encoding="utf-8")

    result = notu_guvenli_guncelle(
        note, "Refreshed body", izinli_kok=vault, dry_run=False, now=date(2026, 12, 23)
    )

    assert result["updated"] is True
    assert result["revision"] == 5
    assert note.read_text(encoding="utf-8").endswith("Refreshed body")
    assert "guncelleme_tarihi: 2026-12-23" in note.read_text(encoding="utf-8")
    backup = Path(result["backup_path"])
    assert backup.is_file()
    assert backup.read_text(encoding="utf-8") == old_content
    assert backup.parent.parent == vault / YEDEK_KLASORU


def test_cli_dry_run_outputs_counts_without_modifying_tmp_vault(tmp_path, capsys):
    vault = tmp_path / "vault"
    note = _write_note(vault / "old.md", "---\ntarih: 2020-01-01\n---\nOriginal body")
    original = note.read_bytes()
    exit_code = cli.main(["--kasa", str(vault), "--gun", "90", "--limit", "5", "--dry-run"])
    output = capsys.readouterr().out
    summary = json.loads(output)
    assert exit_code == 0
    assert summary["tarandi"] == 1
    assert summary["bayat"] == 1
    assert summary["guncellendi"] == 0
    assert summary["dry_run"] is True
    assert note.read_bytes() == original
    assert not (vault / YEDEK_KLASORU).exists()


def test_scheduler_command_is_generated_but_not_run(tmp_path):
    command = zamanlayici_komutu_uret(
        ROOT / "gurkan_ai_bilgi_guncelle_v8_0.py", tmp_path / "vault", siklik="aylik"
    )
    assert command.startswith("schtasks /Create")
    assert "/SC MONTHLY" in command
    assert "--apply" in command


def test_v80_hub_freshness_tab_ast_integration():
    hub_path = ROOT / "gurkan_ai_hub_v8_0.py"
    source = hub_path.read_text(encoding="utf-8")
    ast.parse(source, filename=str(hub_path))
    compile(source, str(hub_path), "exec")
    assert "🔄 Bilgi Artırma & Tazelik Merkezi" in source
    assert "bayat_notlari_bul(vault, gun=int(day_limit))" in source
    assert "kasa_guncelle(" in source
    assert "dry_run=False" in source
    assert "zamanlayici_komutu_uret(" in source
