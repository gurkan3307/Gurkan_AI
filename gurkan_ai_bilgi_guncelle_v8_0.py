"""CLI for safe preview or backed-up hybrid refresh of stale Markdown notes."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Callable, Optional

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from modules.bilgi_tazelik import (  # noqa: E402
    bayat_notlari_bul,
    md_notu_say,
    notu_guvenli_guncelle,
)


def _model_ile_yenile(note: dict) -> Optional[str]:
    """Ask the v8 hybrid orchestrator for a cautious note draft; fallback is not applied."""
    from gurkan_ai_orchestrator_v8_0 import orchestrate

    note_path = Path(note["path"])
    current_content = note_path.read_text(encoding="utf-8")
    prompt = (
        "Aşağıdaki bilgi bankası notunu gözden geçir ve daha açık, güncel tutulabilir bir Markdown taslağı üret. "
        "Yeni doğrulanmamış olgu, tarih, mevzuat maddesi veya kaynak uydurma. Eldeki metinde güncelliği "
        "kanıtlanmayan iddiaları [DOĞRULAMA GEREKİR] olarak işaretle. Yalnızca tam Markdown notunu döndür.\n\n"
        f"Not yolu: {note['relative_path']}\nKategori: {note['category']}\n\n"
        f"Mevcut not:\n{current_content}"
    )
    result = orchestrate(prompt, provider_mode="hibrit", kvkk_maskele=True)
    tasks = result.get("tasks", [])
    if not tasks or any(task.get("status") != "ok" for task in tasks):
        return None
    return "\n\n".join(task.get("output", "").strip() for task in tasks if task.get("output", "").strip()) or None


def kasa_guncelle(
    kasa: str | Path,
    *,
    gun: int = 90,
    limit: int = 20,
    dry_run: bool = True,
    content_provider: Optional[Callable[[dict], Optional[str]]] = None,
) -> dict:
    """Scan a vault and either preview or apply up to ``limit`` safe refreshes."""
    if limit < 1:
        raise ValueError("limit pozitif bir tam sayı olmalıdır.")
    root = Path(kasa).expanduser()
    stale = bayat_notlari_bul(root, gun=gun)
    selected = stale[:limit]
    summary = {
        "kasa": str(root),
        "tarandi": md_notu_say(root),
        "bayat": len(stale),
        "secildi": len(selected),
        "guncellendi": 0,
        "dry_run": bool(dry_run),
        "notlar": [],
        "hatalar": [],
    }
    if dry_run:
        summary["notlar"] = selected
        return summary

    provider = content_provider or _model_ile_yenile
    for note in selected:
        try:
            updated_content = provider(note)
            if not updated_content:
                summary["hatalar"].append({"not": note["relative_path"], "hata": "Model taslağı alınamadı; değişiklik yapılmadı."})
                continue
            result = notu_guvenli_guncelle(
                note["path"], updated_content, izinli_kok=root, dry_run=False
            )
            if result["updated"]:
                summary["guncellendi"] += 1
                summary["notlar"].append({"not": note["relative_path"], "yedek": result["backup_path"], "revizyon": result["revision"]})
        except Exception as exc:
            summary["hatalar"].append({"not": note["relative_path"], "hata": f"{type(exc).__name__}: {exc}"})
    return summary


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="GURKAN AI v8.0 bilgi bankası tazelik tarayıcısı")
    parser.add_argument("--kasa", default=str(ROOT.parent / "GURKAN_AI_Bilgi_Bankasi"), help="Markdown bilgi bankası kökü")
    parser.add_argument("--gun", type=int, default=90, help="Bayatlık eşiği (gün)")
    parser.add_argument("--limit", type=int, default=20, help="Bir çalıştırmada seçilecek azami not")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", dest="dry_run", action="store_true", help="Yalnızca önizle (varsayılan)")
    mode.add_argument("--apply", dest="dry_run", action="store_false", help="Hibrit modelle taslak üret ve yedekli uygula")
    parser.set_defaults(dry_run=True)
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    args = _parser().parse_args(argv)
    if args.gun < 0:
        _parser().error("--gun sıfır veya daha büyük olmalıdır")
    if args.limit < 1:
        _parser().error("--limit pozitif olmalıdır")
    summary = kasa_guncelle(args.kasa, gun=args.gun, limit=args.limit, dry_run=args.dry_run)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if not summary["hatalar"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
