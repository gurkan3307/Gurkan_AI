"""Create commercial, category-scoped SaaS knowledge notes from a fixed topic list."""
from __future__ import annotations

import argparse
import hashlib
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
    "saglik_klinik_otomasyon", "siber_guvenlik_ai_denetim", "lojistik_tedarik_uretim",
    "ik_ise_alim_operasyon", "pazarlama_medya_ugc", "enerji_muhendislik",
)
CATEGORY_CODES = {
    "kvkk_mevzuat": "KVKK", "finans_muhasebe": "FIN", "eticaret_pazaryeri": "ECOM",
    "b2b_satis_otomasyon": "B2B", "yazilim_ai_saas": "SAAS", "saglik_klinik_otomasyon": "HEALTH",
    "siber_guvenlik_ai_denetim": "CYBER", "lojistik_tedarik_uretim": "LOG", "ik_ise_alim_operasyon": "HR",
    "pazarlama_medya_ugc": "MKT", "enerji_muhendislik": "ENERGY",
}
GCORE_REQUIRED_FIELDS = (
    "id", "system_id", "source_url", "source_type", "publication_date", "verification_date",
    "evidence_level", "commercial_value", "use_cases", "related_agents", "tags", "status",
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


def _gcore_id(category: str, title: str) -> str:
    digest = hashlib.sha256(f"{category}|{title}".encode("utf-8")).hexdigest()
    serial = int(digest[:12], 16) % 1_000_000 + 1
    return f"GCORE-{CATEGORY_CODES[category]}-{serial:06d}"


def _frontmatter(category: str, title: str) -> str:
    today = date.today().isoformat()
    tags = [category, "b2b", "saas", "uygulama", "gcore"]
    use_cases = [title, "Operasyonel KPI takibi", "Süreç otomasyonu ve iyileştirme"]
    related_agents = [category, "bilgi_bankasi_yoneticisi", "arastirma_dogrulama"]
    return (
        "---\n"
        f"id: {json.dumps(_gcore_id(category, title), ensure_ascii=False)}\n"
        f"system_id: {json.dumps('GCORE-' + CATEGORY_CODES[category], ensure_ascii=False)}\n"
        f"title: {json.dumps(title, ensure_ascii=False)}\n"
        f"category: {json.dumps(category, ensure_ascii=False)}\n"
        'source_url: "not_provided"\n'
        'source_type: "model_generated"\n'
        f"publication_date: {today}\n"
        "verification_date: null\n"
        'evidence_level: "D_model_draft"\n'
        "commercial_value: 3\n"
        f"use_cases: {json.dumps(use_cases, ensure_ascii=False)}\n"
        f"related_agents: {json.dumps(related_agents, ensure_ascii=False)}\n"
        f"tags: {json.dumps(tags, ensure_ascii=False)}\n"
        'status: "taslak_dogrulama_bekliyor"\n'
        f'kategori: "{category}"\n'
        f'tarih: "{today}"\n'
        f'guncelleme_tarihi: "{today}"\n'
        "revizyon: 1\n"
        f"etiketler: {json.dumps(tags, ensure_ascii=False)}\n"
        'kaynak: "GURKAN AI v8.0 sektörel üretici"\n'
        "---\n\n"
        f"# {title.replace(chr(10), ' ').replace(chr(13), ' ')}\n\n"
    )


def _content_fingerprint(content: str) -> str:
    normalized = " ".join(content.casefold().split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def kalite_kapisi_dogrula(not_icerigi: str, mevcut_ozetler: Optional[set[str]] = None) -> dict:
    """Validate required GCORE properties, useful content length, genericity, and exact repeats."""
    errors: list[str] = []
    match = re.match(r"\A---\s*\n(.*?)\n---\s*\n(.*)\Z", not_icerigi, flags=re.DOTALL)
    if not match:
        return {"kabul": False, "hatalar": ["GCORE YAML frontmatter bulunamadı."]}
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        field = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*)\s*:\s*(.*?)\s*$", line)
        if field:
            fields[field.group(1)] = field.group(2)
    missing = [field for field in GCORE_REQUIRED_FIELDS if field not in fields or fields[field] == ""]
    if missing:
        errors.append("Zorunlu GCORE alanları eksik: " + ", ".join(missing))
    for list_field in ("use_cases", "related_agents", "tags"):
        if list_field in fields:
            try:
                parsed = json.loads(fields[list_field])
                if not isinstance(parsed, list) or not parsed:
                    errors.append(f"{list_field} boş veya liste biçiminde değil.")
            except json.JSONDecodeError:
                errors.append(f"{list_field} geçerli YAML/JSON liste biçiminde değil.")
    if "commercial_value" in fields:
        try:
            value = int(fields["commercial_value"])
            if not 1 <= value <= 5:
                errors.append("commercial_value 1–5 aralığında olmalı.")
        except ValueError:
            errors.append("commercial_value sayısal olmalı.")

    body = match.group(2).strip()
    words = re.findall(r"[^\W_]+", body, flags=re.UNICODE)
    if len(body) < 280 or len(words) < 35:
        errors.append("İçerik çok kısa; en az 280 karakter ve 35 kelime olmalı.")
    generic_patterns = (
        r"bu konu\s+(?:çok\s+)?önemlidir", r"önemli bir konudur",
        r"çeşitli faydalar sağlar", r"işletmeler için önemlidir",
    )
    if any(re.search(pattern, body, flags=re.IGNORECASE) for pattern in generic_patterns):
        errors.append("İçerik jenerik ifade içeriyor.")
    fingerprint = _content_fingerprint(body)
    if mevcut_ozetler is not None and fingerprint in mevcut_ozetler:
        errors.append("Aynı içerik daha önce kaydedilmiş.")
    return {"kabul": not errors, "hatalar": errors, "icerik_ozeti": fingerprint}


def _existing_content_fingerprints(kasa: Path) -> set[str]:
    if not kasa.is_dir():
        return set()
    fingerprints = set()
    for path in kasa.rglob("*.md"):
        try:
            if path.is_file() and not path.is_symlink():
                text = path.read_text(encoding="utf-8")
                match = re.match(r"\A---\s*\n.*?\n---\s*\n(.*)\Z", text, flags=re.DOTALL)
                content = match.group(1) if match else text
                fingerprints.add(_content_fingerprint(content))
        except (OSError, UnicodeError):
            continue
    return fingerprints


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
    content_fingerprints = _existing_content_fingerprints(root) if apply else set()
    new_topics = [(cat, title) for cat, title in selected if _slug(title).casefold() not in existing][:limit]
    summary = {
        "kategori": kategori, "aday": len(selected), "atlanan_mevcut": len(selected) - len([pair for pair in selected if _slug(pair[1]).casefold() not in existing]),
        "secildi": len(new_topics), "olusturuldu": 0, "kalite_reddedildi": 0,
        "dry_run": not apply, "notlar": [],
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
            document = _frontmatter(category, title) + body.strip() + "\n"
            quality = kalite_kapisi_dogrula(document, content_fingerprints)
            if not quality["kabul"]:
                status = "HATA"
                detail = "; ".join(quality["hatalar"])
                summary["kalite_reddedildi"] += 1
                summary["notlar"].append({
                    "kategori": category, "baslik": title, "dosya": str(destination),
                    "durum": "kalite_kapisi_reddetti", "kalite_hatalari": quality["hatalar"],
                })
                elapsed = time.perf_counter() - run_started
                average = elapsed / index
                remaining_minutes = average * max(0, target - index) / 60
                detail_inline = re.sub(r"\s+", " ", detail).strip()
                print(
                    f"[{index}/{target}] {status} ({detail_inline}) | Kalan: {target - index} not | "
                    f"Ort: {average:.1f} sn/not | Tahmini kalan: ~{remaining_minutes:.1f} dk | "
                    f"{category}/{destination.name}",
                    file=sys.stderr, flush=True,
                )
                continue
            try:
                created = _write_new_note(destination, document)
                if created:
                    summary["olusturuldu"] += 1
                    content_fingerprints.add(quality["icerik_ozeti"])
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
