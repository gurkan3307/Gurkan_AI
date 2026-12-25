"""Safe one-command sector generation, optional indexing, and freshness summary."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parent
DEFAULT_VAULT = ROOT.parent / "GURKAN_AI_Bilgi_Bankasi"
SECTOR_SCRIPT = ROOT / "gurkan_ai_sektorel_uret_v8_0.py"
INDEX_SCRIPT = ROOT / "indeksle_v2.py"
CATEGORIES = (
    "kvkk_mevzuat", "finans_muhasebe", "eticaret_pazaryeri", "b2b_satis_otomasyon", "yazilim_ai_saas",
    "saglik_klinik_otomasyon", "siber_guvenlik_ai_denetim", "lojistik_tedarik_uretim",
    "ik_ise_alim_operasyon", "pazarlama_medya_ugc", "enerji_muhendislik",
)


def _run(command: list[str]) -> subprocess.CompletedProcess[str]:
    """Capture child stdout while streaming stderr to this process immediately."""
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    process = subprocess.Popen(
        command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, encoding="utf-8", errors="replace", env=env,
    )
    stdout_parts: list[str] = []
    stderr_parts: list[str] = []

    def capture_stdout() -> None:
        assert process.stdout is not None
        stdout_parts.extend(process.stdout.readlines())

    def stream_stderr() -> None:
        assert process.stderr is not None
        for line in process.stderr:
            stderr_parts.append(line)
            sys.stderr.write(line)
            sys.stderr.flush()

    stdout_thread = threading.Thread(target=capture_stdout, daemon=True)
    stderr_thread = threading.Thread(target=stream_stderr, daemon=True)
    stdout_thread.start()
    stderr_thread.start()
    returncode = process.wait()
    stdout_thread.join()
    stderr_thread.join()
    return subprocess.CompletedProcess(command, returncode, "".join(stdout_parts), "".join(stderr_parts))


def run_pipeline(
    *, kategori: str = "tumu", limit: int = 25, kasa: str | Path = DEFAULT_VAULT,
    apply: bool = False,
    runner: Optional[Any] = None,
) -> dict[str, Any]:
    if kategori != "tumu" and kategori not in CATEGORIES:
        raise ValueError("Geçersiz kategori.")
    if limit < 1:
        raise ValueError("limit pozitif olmalıdır.")
    root = Path(kasa).expanduser().resolve()
    command_runner = runner or _run
    generation = command_runner([
        sys.executable, str(SECTOR_SCRIPT), "--kategori", kategori,
        "--limit", str(limit), "--kasa", str(root), "--apply" if apply else "--dry-run",
    ])
    report: dict[str, Any] = {"durum": "ok", "dry_run": not apply, "uretim": None, "indeks": "calistirilmadi", "tazelik": {}}
    if generation.returncode != 0:
        report.update(durum="hata", hata_detay=(generation.stderr or generation.stdout).strip())
        return report
    try:
        report["uretim"] = json.loads(generation.stdout)
    except json.JSONDecodeError as exc:
        report.update(durum="hata", hata_detay=f"Üretici JSON çıktısı okunamadı: {exc}")
        return report

    created = int(report["uretim"].get("olusturuldu", 0))
    # The stock indexer has a fixed production vault. Never let a custom/test vault
    # trigger indexing against the real knowledge bank.
    if apply and created:
        if root == DEFAULT_VAULT.resolve():
            print("[INDEKS] RAG indeksi güncelleniyor...", file=sys.stderr, flush=True)
            indexed = command_runner([sys.executable, str(INDEX_SCRIPT)])
            report["indeks"] = "tamamlandi" if indexed.returncode == 0 else "hata"
            if indexed.returncode:
                report["indeks_hata"] = (indexed.stderr or indexed.stdout).strip()
        else:
            report["indeks"] = "ozel_kasa_icin_atlandi"

    try:
        from modules.bilgi_tazelik import bayat_notlari_bul

        sector_root = root / "Sektorel_Bilgi_Bankasi"
        stale = bayat_notlari_bul(sector_root) if sector_root.is_dir() else []
        report["tazelik"] = {"taranan": sum(1 for _ in sector_root.rglob("*.md")) if sector_root.is_dir() else 0, "bayat": len(stale), "ornekler": stale[:10]}
    except Exception as exc:
        report["tazelik"] = {"hata": f"{type(exc).__name__}: {exc}"}
    return report


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="GURKAN AI v8.0 sektörel üretim ve indeks hattı")
    parser.add_argument("--kategori", choices=("tumu",) + CATEGORIES, default="tumu")
    parser.add_argument("--limit", type=int, default=25)
    parser.add_argument("--kasa", default=str(DEFAULT_VAULT))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", dest="apply", action="store_false", help="Güvenli önizleme (varsayılan)")
    mode.add_argument("--apply", dest="apply", action="store_true", help="Üretimi uygula")
    parser.set_defaults(apply=False)
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    args = _parser().parse_args(argv)
    report = run_pipeline(kategori=args.kategori, limit=args.limit, kasa=args.kasa, apply=args.apply)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["durum"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
