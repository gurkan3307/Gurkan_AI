"""Create commercial, category-scoped SaaS knowledge notes from a fixed topic list."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import unicodedata
from datetime import date
from pathlib import Path
from typing import Callable, Optional

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

CATEGORIES = (
    "kvkk_mevzuat", "finans_muhasebe", "eticaret_pazaryeri",
    "b2b_satis_otomasyon", "yazilim_ai_saas",
)
TOPICS_FILE = ROOT / "sektorel_konular.txt"
DEFAULT_VAULT = ROOT.parent / "GURKAN_AI_Bilgi_Bankasi"


def load_topics(path: str | Path = TOPICS_FILE) -> list[tuple[str, str]]:
    topics = []
    for line_number, raw in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "|" not in line:
            raise ValueError(f"{path}:{line_number}: kategori|başlık bekleniyor")
        category, title = (part.strip() for part in line.split("|", 1))
        if category not in CATEGORIES or not title:
            raise ValueError(f"{path}:{line_number}: bilinmeyen kategori veya boş başlık")
        topics.append((category, title))
    return topics


def _slug(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = "".join(char for char in normalized if not unicodedata.combining(char))
    slug = re.sub(r"[^A-Za-z0-9]+", "_", ascii_text).strip("_").lower()
    return slug[:120] or "sektorel_not"


def _existing_note_keys(kasa: Path) -> set[str]:
    """Read all current Markdown names once so generation never overwrites a note."""
    if not kasa.is_dir():
        return set()
    return {path.stem.casefold() for path in kasa.rglob("*.md") if path.is_file()}


def _generate(title: str, category: str) -> dict:
    from gurkan_ai_orchestrator_v8_0 import complete_prompt

    prompt = (
        "Türkçe, uygulanabilir ve B2B SaaS ekiplerine yönelik kapsamlı bir bilgi notu yaz. "
        "Somut iş akışı, kontrol adımları, ölçülebilir KPI ve uygulama riskleri ekle. "
        "Hukuk/mevzuat veya güncel piyasa olgularında kaynak uydurma; doğrulanması gereken noktaları belirt. "
        "Yalnızca Markdown gövdesi döndür, YAML frontmatter ekleme.\n\n"
        f"Kategori: {category}\nKonu: {title}"
    )
    return complete_prompt(
        prompt,
        provider_mode="hibrit",
        kvkk_maskele=True,
        timeout=120,
        max_tokens=1050,
    )


def _frontmatter(category: str, title: str) -> str:
    today = date.today().isoformat()
    tags = [category, "b2b", "saas", "uygulama"]
    safe_title = title.replace('"', "'")
    return (
        "---\n"
        f'kategori: "{category}"\n'
        f'tarih: "{today}"\n'
        f'guncelleme_tarihi: "{today}"\n'
        "revizyon: 1\n"
        f"etiketler: [{', '.join(tags)}]\n"
        'kaynak: "GURKAN AI v8.0 sektörel üretici"\n'
        "---\n\n"
        f"# {safe_title}\n\n"
    )


def _write_new_note(path: Path, text: str) -> bool:
    """Create exclusively; if another process created the note, leave it untouched."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return False
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        try:
            path.unlink()
        except OSError:
            pass
        raise
    return True


def generate(
    topics_path: str | Path = TOPICS_FILE,
    kasa: str | Path = DEFAULT_VAULT,
    *,
    kategori: str = "tumu",
    limit: int = 25,
    apply: bool = False,
    generator: Optional[Callable[[str, str], Optional[str]]] = None,
) -> dict:
    if kategori != "tumu" and kategori not in CATEGORIES:
        raise ValueError("Geçersiz kategori.")
    if limit < 1:
        raise ValueError("limit pozitif olmalıdır.")
    selected = [(cat, title) for cat, title in load_topics(topics_path) if kategori == "tumu" or cat == kategori]
    root = Path(kasa).expanduser()
    # Do not create the vault in dry-run mode.
    existing = _existing_note_keys(root)
    new_topics = [(cat, title) for cat, title in selected if _slug(title).casefold() not in existing][:limit]
    summary = {
        "kategori": kategori, "aday": len(selected), "atlanan_mevcut": len(selected) - len([pair for pair in selected if _slug(pair[1]).casefold() not in existing]),
        "secildi": len(new_topics), "olusturuldu": 0, "dry_run": not apply, "notlar": [],
    }
    if not apply:
        summary["notlar"] = [{"kategori": cat, "baslik": title, "dosya": str(root / "Sektorel_Bilgi_Bankasi" / cat / f"{_slug(title)}.md")} for cat, title in new_topics]
        return summary

    produce = generator or (lambda title, cat: _generate(title, cat))
    target = len(new_topics)
    run_started = time.perf_counter()
    for index, (category, title) in enumerate(new_topics, 1):
        destination = root / "Sektorel_Bilgi_Bankasi" / category / f"{_slug(title)}.md"
        try:
            generated = produce(title, category)
        except Exception as exc:
            generated = {"status": "fallback", "error": f"{type(exc).__name__}: {exc}"}
        if isinstance(generated, dict):
            body = generated.get("content") if generated.get("status") == "ok" else None
            error_detail = generated.get("error") or "Model yanıtı boş veya başarısız."
        else:
            body = generated
            error_detail = "Model içeriği boş döndü."
        status = "OK"
        detail = ""
        if not isinstance(body, str) or not body.strip():
            status = "HATA"
            detail = str(error_detail)
            summary["notlar"].append({
                "kategori": category, "baslik": title,
                "durum": "model_fallback_atlandi", "hata_detay": error_detail,
            })
        else:
            try:
                created = _write_new_note(destination, _frontmatter(category, title) + body.strip() + "\n")
                if created:
                    summary["olusturuldu"] += 1
                    note_status = "olusturuldu"
                else:
                    status = "ATLANDI"
                    detail = "dosya başka işlem tarafından oluşturuldu"
                    note_status = "mevcut_atlandi"
                summary["notlar"].append({"kategori": category, "baslik": title, "dosya": str(destination), "durum": note_status})
            except Exception as exc:
                status = "HATA"
                detail = f"{type(exc).__name__}: {exc}"
                summary["notlar"].append({
                    "kategori": category, "baslik": title, "dosya": str(destination),
                    "durum": "yazma_hatasi", "hata_detay": detail,
                })

        elapsed = time.perf_counter() - run_started
        average = elapsed / index
        remaining_minutes = average * max(0, target - index) / 60
        detail_inline = re.sub(r"\s+", " ", detail).strip()
        status_text = status if not detail_inline else f"{status} ({detail_inline})"
        print(
            f"[{index}/{target}] {status_text} | Kalan: {target - index} not | "
            f"Ort: {average:.1f} sn/not | Tahmini kalan: ~{remaining_minutes:.1f} dk | "
            f"{category}/{destination.name}",
            file=sys.stderr, flush=True,
        )
    return summary


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="GURKAN AI v8.0 sektörel bilgi üreticisi")
    parser.add_argument("--kategori", choices=("tumu",) + CATEGORIES, default="tumu")
    parser.add_argument("--limit", type=int, default=25)
    parser.add_argument("--kasa", default=str(DEFAULT_VAULT))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", dest="apply", action="store_false", help="Yalnızca önizleme (varsayılan)")
    mode.add_argument("--apply", dest="apply", action="store_true", help="Modelle üret ve yeni notları diske yaz")
    parser.set_defaults(apply=False)
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    args = _parser().parse_args(argv)
    summary = generate(kategori=args.kategori, limit=args.limit, kasa=args.kasa, apply=args.apply)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
