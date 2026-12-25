"""Lightweight category-filtered search over indeksle_v2.py's vector index."""
from __future__ import annotations

import json
import re
from pathlib import Path
from pathlib import PureWindowsPath
from typing import Any, Callable, Optional

import numpy as np

CATEGORIES = (
    "kvkk_mevzuat", "finans_muhasebe", "eticaret_pazaryeri",
    "b2b_satis_otomasyon", "yazilim_ai_saas",
    "saglik_klinik_otomasyon", "siber_guvenlik_ai_denetim", "lojistik_tedarik_uretim",
    "ik_ise_alim_operasyon", "pazarlama_medya_ugc", "enerji_muhendislik",
)
MODEL_NAME = "intfloat/multilingual-e5-small"
_REPARSE_POINT = 0x0400


def _is_linklike(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return path.is_symlink() or bool(getattr(info, "st_file_attributes", 0) & _REPARSE_POINT)


def not_icerigini_guvenli_oku(
    kaynak_yolu: str | Path,
    bilgi_bankasi_koku: str | Path,
    *,
    max_bytes: int = 1_000_000,
) -> dict[str, Any]:
    """Read one indexed Markdown file only when it stays inside the knowledge vault."""
    raw = str(kaynak_yolu).replace("\\", "/")
    supplied_windows = PureWindowsPath(str(kaynak_yolu))
    relative = Path(raw)
    if relative.is_absolute() or supplied_windows.is_absolute() or supplied_windows.drive or ".." in relative.parts:
        return {"durum": "guvenlik_engeli", "uyari": "Kaynak yolu güvenlik nedeniyle reddedildi.", "icerik": None}
    if relative.suffix.casefold() != ".md" or not relative.parts:
        return {"durum": "gecersiz_yol", "uyari": "Kaynak bir Markdown notu değil.", "icerik": None}

    root = Path(bilgi_bankasi_koku).expanduser()
    try:
        root = root.resolve(strict=True)
    except (OSError, RuntimeError):
        return {"durum": "kasa_yok", "uyari": "Bilgi bankası klasörü bulunamadı.", "icerik": None}
    if not root.is_dir():
        return {"durum": "kasa_yok", "uyari": "Bilgi bankası klasörü bulunamadı.", "icerik": None}
    candidate = root.joinpath(*relative.parts)
    try:
        cursor = root
        for part in relative.parts:
            cursor = cursor / part
            if _is_linklike(cursor):
                return {"durum": "guvenlik_engeli", "uyari": "Kaynak yolu symlink/reparse point içerdiği için reddedildi.", "icerik": None}
        resolved = candidate.resolve(strict=True)
        if not resolved.is_relative_to(root):
            return {"durum": "guvenlik_engeli", "uyari": "Kaynak bilgi bankası klasörünün dışında.", "icerik": None}
        if not resolved.is_file():
            raise FileNotFoundError(resolved)
        if resolved.stat().st_size > max_bytes:
            return {"durum": "boyut_limiti", "uyari": "Not önizlemesi boyut sınırını aşıyor.", "icerik": None}
        content = resolved.read_text(encoding="utf-8")
        return {"durum": "ok", "uyari": None, "icerik": content}
    except FileNotFoundError:
        return {"durum": "bulunamadi", "uyari": "Kaynak not dosyası bulunamadı.", "icerik": None}
    except (OSError, UnicodeError, RuntimeError):
        return {"durum": "okunamadi", "uyari": "Kaynak notu okunamadı.", "icerik": None}


def aksiyon_plani_uret(
    sources: list[dict[str, Any]],
    *,
    llm_call: Optional[Callable[[str], Any]] = None,
) -> dict[str, Any]:
    """Build an action plan from local note excerpts with the configured local Qwen model."""
    usable = [item for item in sources if item.get("icerik", "").strip()][:5]
    if not usable:
        return {"durum": "kaynak_yok", "uyari": "Aksiyon planı için okunabilir kaynak not bulunamadı.", "markdown": None}
    context = []
    for index, item in enumerate(usable, 1):
        excerpt = re.sub(r"\s+", " ", str(item["icerik"])).strip()[:3500]
        context.append(f"[{index}] Başlık: {item.get('baslik', 'Başlıksız')}\nKaynak dosya: {item.get('yol', '')}\nİçerik özeti/alıntısı: {excerpt}")
    prompt = (
        "Yalnızca aşağıdaki kaynak bağlamına dayanarak Türkçe yanıt ver. Bilgi uydurma. "
        "Markdown biçiminde şu iki bölümü üret: ## Kısa Durum Özeti ve ## Uygulanabilir 5 Adımlı Aksiyon Planı. "
        "Aksiyonları net, uygulanabilir ve sıralı yaz. Kaynak dosyaları yanıtın sonunda ayrıca listelenecek.\n\n"
        + "\n\n".join(context)
    )
    try:
        if llm_call is None:
            from gurkan_ai_orchestrator_v8_0 import complete_prompt

            result = complete_prompt(
                prompt, provider_mode="yerel", kvkk_maskele=True,
                timeout=120, max_tokens=1050,
            )
            if result.get("status") != "ok" or not result.get("content"):
                detail = result.get("error") or "LM Studio yanıt üretmedi."
                return {"durum": "model_hatasi", "uyari": f"Yerel LM Studio erişilemiyor veya yanıt vermedi: {detail}", "markdown": None}
            answer = str(result["content"]).strip()
        else:
            answer = str(llm_call(prompt)).strip()
        if not answer:
            return {"durum": "model_hatasi", "uyari": "Yerel model boş yanıt döndürdü.", "markdown": None}
    except Exception as exc:
        return {"durum": "model_hatasi", "uyari": f"Yerel LM Studio erişilemiyor veya yanıt vermedi ({type(exc).__name__}).", "markdown": None}

    source_lines = [f"- **{item.get('baslik', 'Başlıksız')}** — `{item.get('yol', '')}`" for item in usable]
    markdown = answer + "\n\n## Kullanılan Kaynak Dosyalar\n" + "\n".join(source_lines) + "\n"
    return {"durum": "ok", "uyari": None, "markdown": markdown}


def _category_from_path(value: str) -> Optional[str]:
    parts = [part.casefold() for part in Path(value.replace("\\", "/")).parts]
    for category in CATEGORIES:
        if category.casefold() in parts:
            return category
    return None


def _encode_query(query: str) -> np.ndarray:
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(MODEL_NAME)
    return np.asarray(model.encode([f"query: {query}"], normalize_embeddings=True)[0], dtype=np.float32)


def sektorel_rag_ara(
    query: str,
    *,
    indeks_dir: str | Path = Path(__file__).resolve().parents[1] / "indeks",
    kategori: str = "tumu",
    limit: int = 5,
    encoder: Optional[Callable[[str], Any]] = None,
) -> dict[str, Any]:
    """Search existing normalized vectors; sector categories match metadata path components."""
    if not query.strip():
        raise ValueError("Arama sorgusu boş olamaz.")
    if kategori != "tumu" and kategori not in CATEGORIES:
        raise ValueError("Geçersiz sektörel kategori.")
    if isinstance(limit, bool) or limit < 1:
        raise ValueError("limit pozitif olmalıdır.")

    root = Path(indeks_dir)
    meta_path, vectors_path = root / "meta.json", root / "emb.npy"
    if not meta_path.is_file() or not vectors_path.is_file():
        return {"durum": "indeks_yok", "uyari": "Sektörel RAG indeksi bulunamadı. Önce indeks oluşturun.", "sonuclar": []}
    try:
        metadata = json.loads(meta_path.read_text(encoding="utf-8"))
        vectors = np.load(vectors_path, mmap_mode="r", allow_pickle=False)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return {"durum": "indeks_okunamadi", "uyari": f"RAG indeksi okunamadı: {type(exc).__name__}", "sonuclar": []}
    if not isinstance(metadata, list) or not metadata or vectors.ndim != 2 or vectors.shape[0] == 0:
        return {"durum": "indeks_bos", "uyari": "RAG indeksi boş; gösterilecek kayıt yok.", "sonuclar": []}
    row_count = min(len(metadata), vectors.shape[0])
    indices = [i for i in range(row_count) if kategori == "tumu" or _category_from_path(str(metadata[i].get("yol", ""))) == kategori]
    if not indices:
        return {"durum": "sonuc_yok", "uyari": "Seçilen kategoride indeks kaydı bulunamadı.", "sonuclar": []}

    vector = np.asarray((encoder or _encode_query)(query), dtype=np.float32).reshape(-1)
    if vector.size != vectors.shape[1]:
        raise ValueError(f"Sorgu vektör boyutu indekse uymuyor ({vector.size} != {vectors.shape[1]}).")
    matrix = np.asarray(vectors[indices], dtype=np.float32)
    scores = matrix @ vector
    ranked = sorted(range(len(indices)), key=lambda pos: float(scores[pos]), reverse=True)[:limit]
    results = []
    for position in ranked:
        item = metadata[indices[position]]
        results.append({
            "yol": str(item.get("yol", item.get("dosya", ""))),
            "baslik": str(item.get("baslik", item.get("dosya", "Başlıksız kayıt"))),
            "url": str(item.get("url", "")),
            "kategori": _category_from_path(str(item.get("yol", ""))) or "genel",
            "skor": round(float(scores[position]), 6),
        })
    return {"durum": "ok", "uyari": None, "sonuclar": results}

