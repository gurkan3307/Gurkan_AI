# -*- coding: utf-8 -*-
"""
GURKAN AI — 5 notluk guvenli kalite kontrol ve test araci
- Ana bilgi bankasina otomatik yazmaz.
- bilgi_uret_v43.py dosyasini calistirmaz veya degistirmez.
- LM Studio OpenAI uyumlu API'sini kullanir.
- Bos / reasoning-only / kesilmis yanitlari reddeder.
- Notlari ikinci bir model kontrolunden gecirir.
- Kaynak URL'lerini istege bagli olarak kontrol eder.
- Ana bilgi bankasina aktarimdan once insan onayi ister.

Kullanim:
  python GURKAN_AI_5_not_kalite_kontrol.py

Varsayilan model: qwen/qwen3-8b
Sunucu: http://127.0.0.1:1234
"""

from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

BASE_DIR = Path(__file__).resolve().parent
SERVER = "http://127.0.0.1:1234"
MODEL_OVERRIDE = ""  # Gerekirse buraya LM Studio model kimligini yaz.
MAX_TOKENS = 1800
REQUEST_TIMEOUT = 240
SOURCE_CHECK_TIMEOUT = 8
CHECK_SOURCE_URLS = True
REQUIRE_SOURCE_URLS = True

TEST_TOPICS = [
    "Büyük dil modeli",
    "Derin öğrenme",
    "Derin öğrenme yazılımlarının karşılaştırılması",
    "Dil modeli",
    "Yapay sinir ağı",
]

SYSTEM_PROMPT = """Türkçe teknik içerik editörüsün. Yalnızca doğrulanabilir, dikkatli ve açık bilgi yaz.
Bilmediğin ayrıntıyı uydurma; belirsizliği açıkça belirt. Kaynak olarak gerçek ve konuya uygun
kurumsal dokümantasyon, akademik yayın veya güvenilir birincil kaynak URL'si ver.
Uydurma URL, yayın, yazar, tarih, istatistik veya alıntı üretme. Kaynak bulamıyorsan bunu açıkça yaz.
'analysis', 'reasoning' veya iç düşünce metni verme; yalnızca kullanıcıya yönelik nihai içeriği ver."""

def safe_print(*args: Any) -> None:
    print(*args, flush=True)

def normalize_title(title: str) -> str:
    title = unicodedata.normalize("NFKC", title)
    title = re.sub(r"\s+", " ", title).strip()
    return title

def slugify(title: str) -> str:
    s = unicodedata.normalize("NFKD", title)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s or "not"

def api_request(path: str, payload: dict | None = None, timeout: int = 20) -> dict:
    url = SERVER.rstrip("/") + path
    if payload is None:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
    else:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            url, data=data,
            headers={"Content-Type": "application/json; charset=utf-8",
                     "Accept": "application/json"},
            method="POST",
        )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        raw = response.read().decode("utf-8", errors="replace")
    return json.loads(raw)

def get_chat_model() -> str:
    data = api_request("/v1/models", timeout=10)
    ids = [item.get("id", "") for item in data.get("data", []) if item.get("id")]
    chat_ids = [m for m in ids if "embed" not in m.lower()]
    if MODEL_OVERRIDE:
        if MODEL_OVERRIDE not in ids:
            raise RuntimeError(f"MODEL_OVERRIDE model listesinde bulunamadi: {MODEL_OVERRIDE}")
        return MODEL_OVERRIDE
    if not chat_ids:
        raise RuntimeError("LM Studio'da sohbet modeli yuklu degil. Qwen3-8B'yi yukleyin.")
    # Qwen3-8B varsa onu seç; yoksa ilk embedding olmayan modeli seç.
    for model_id in chat_ids:
        if "qwen3-8b" in model_id.lower():
            return model_id
    return chat_ids[0]

def extract_final_content(data: dict) -> tuple[str, str, str]:
    """reasoning_content asla nihai not olarak kullanilmaz."""
    choices = data.get("choices") or []
    if not choices:
        return "", "missing_choice", str(data.get("model", ""))
    choice = choices[0] or {}
    message = choice.get("message") or {}
    content = message.get("content")
    finish_reason = str(choice.get("finish_reason") or "")
    model = str(data.get("model") or "")
    if not isinstance(content, str):
        content = ""
    content = content.strip()
    # Bazı API yanıtlarında content liste olabilir; metin parçalarını birleştir.
    if not content and isinstance(message.get("content"), list):
        parts = []
        for part in message["content"]:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                parts.append(part["text"])
        content = "\n".join(parts).strip()
    return content, finish_reason, model

def chat(messages: list[dict], max_tokens: int = MAX_TOKENS) -> tuple[str, str, str]:
    model = get_chat_model()
    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.2,
        "max_tokens": max_tokens,
        "stream": False,
    }
    data = api_request("/v1/chat/completions", payload, timeout=REQUEST_TIMEOUT)
    content, finish_reason, returned_model = extract_final_content(data)
    return content, finish_reason, returned_model or model

def source_urls(text: str) -> list[str]:
    found = re.findall(r"https?://[^\s)\]}>\"']+", text)
    cleaned = []
    for url in found:
        url = url.rstrip(".,;:")
        if url not in cleaned:
            cleaned.append(url)
    return cleaned

def check_url(url: str) -> tuple[bool, str]:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False, "gecersiz URL"
    req = urllib.request.Request(
        url, headers={"User-Agent": "GURKAN-AI-Source-Checker/1.0"},
        method="HEAD",
    )
    try:
        with urllib.request.urlopen(req, timeout=SOURCE_CHECK_TIMEOUT) as response:
            return 200 <= response.status < 400, f"HTTP {response.status}"
    except urllib.error.HTTPError as e:
        # Bazı siteler HEAD'i reddeder; GET ile küçük bir istek dene.
        if e.code in (403, 405, 501):
            try:
                req = urllib.request.Request(
                    url, headers={"User-Agent": "GURKAN-AI-Source-Checker/1.0"},
                    method="GET",
                )
                with urllib.request.urlopen(req, timeout=SOURCE_CHECK_TIMEOUT) as response:
                    response.read(512)
                    return 200 <= response.status < 400, f"GET HTTP {response.status}"
            except Exception as inner:
                return False, f"kontrol edilemedi: {type(inner).__name__}"
        return False, f"HTTP {e.code}"
    except Exception as e:
        return False, f"kontrol edilemedi: {type(e).__name__}"

def format_and_validate(title: str, content: str, finish_reason: str) -> tuple[str, list[str]]:
    issues = []
    content = content.replace("\r\n", "\n").replace("\r", "\n").strip()
    content = unicodedata.normalize("NFC", content)
    if not content:
        issues.append("Nihai content bos; reasoning_content ile doldurulmayacak.")
        return "", issues
    if finish_reason == "length":
        issues.append("Yanıt token sınırında kesilmiş olabilir (finish_reason=length).")
    if len(content) < 700:
        issues.append(f"İçerik kısa ({len(content)} karakter); kapsam kontrolü gerekli.")
    if len(content) > 18000:
        issues.append("İçerik beklenenden çok uzun; inceleme gerekli.")
    if re.search(r"(?im)^\s*(analysis|reasoning_content|let me think|okay, the user)", content):
        issues.append("Yanıtta iç muhakeme/teknik alan sızıntısı olasılığı.")
    if not re.search(r"(?im)^#{1,3}\s+", content):
        issues.append("Markdown başlıkları bulunamadı.")
    if "Kaynak" not in content and "kaynak" not in content:
        issues.append("Kaynaklar bölümü bulunamadı.")
    return content, issues

def make_note(title: str) -> tuple[str, dict]:
    user_prompt = f"""Şu başlık için kaynaklı, Türkçe bir bilgi bankası notu hazırla: {title}

ZORUNLU biçim:
# {title}

## Kısa tanım
## Nasıl çalışır / temel kavramlar
## Kullanım alanları
## Avantajlar ve sınırlılıklar
## Sık karıştırılan noktalar
## Kaynaklar
- [Kaynağın adı](https://gerçek-kaynak-URL)

Kurallar:
- 700–1800 kelime hedefle; gereksiz uzatma.
- Tarihe duyarlı bilgilerde tarih belirt veya kesin olmayan güncellik iddiasından kaçın.
- En az 2 uygun kaynak URL'si ekle. Tercihen resmî dokümantasyon, akademik yayın veya birincil kaynak.
- Kaynakları gerçekten bildiğin URL'lerden seç; URL uydurma.
- Kaynakların her birinin hangi iddiayı desteklediğini kısa biçimde açıkla.
- Kaynakla desteklenmeyen özel iddia, istatistik veya tarih üretme.
- İç düşünce/analysis metni yazma; sadece nihai notu döndür.
"""
    content, finish_reason, model = chat([
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ])
    content, issues = format_and_validate(title, content, finish_reason)
    meta = {
        "title": title,
        "model": model,
        "finish_reason": finish_reason,
        "characters": len(content),
        "initial_issues": issues,
        "status": "generated" if content else "rejected_empty",
    }
    return content, meta

def review_note(title: str, content: str) -> tuple[dict, str]:
    prompt = f"""Aşağıdaki taslağı kalite kontrolünden geçir. İnternetten yeni kaynak uydurma.
Yalnızca JSON döndür, başka metin yazma. Şema:
{{
 "verdict": "PASS" veya "REVISE" veya "REJECT",
 "factual_risks": ["somut şüpheli iddia; yoksa boş liste"],
 "outdated_risks": ["güncellik riski; yoksa boş liste"],
 "language_issues": ["Türkçe/biçim sorunu; yoksa boş liste"],
 "source_issues": ["kaynakların doğrulanması gereken yönleri; yoksa boş liste"],
 "revision_instructions": ["gerekiyorsa kısa düzeltme talimatı"]
}}
Başlık: {title}
Taslak:
{content[:16000]}
"""
    response, finish_reason, model = chat([
        {"role": "system", "content": "Titiz bir Türkçe teknik editörüsün. İç düşünceyi değil, yalnızca istenen JSON'u döndür."},
        {"role": "user", "content": prompt},
    ], max_tokens=1200)
    if not response.strip() or finish_reason == "length":
        return {"verdict": "REJECT", "review_error": "Boş veya kesilmiş editör yanıtı."}, model
    # JSON bloğu dışında metin varsa yalnızca ilk JSON nesnesini ayıkla.
    match = re.search(r"\{.*\}", response, flags=re.S)
    if not match:
        return {"verdict": "REJECT", "review_error": "Editör yanıtı geçerli JSON değil."}, model
    try:
        result = json.loads(match.group(0))
        if result.get("verdict") not in {"PASS", "REVISE", "REJECT"}:
            result["verdict"] = "REJECT"
        return result, model
    except json.JSONDecodeError:
        return {"verdict": "REJECT", "review_error": "Editör JSON'u çözümlenemedi."}, model

def run() -> int:
    safe_print("=" * 72)
    safe_print("GURKAN AI — 5 NOTLUK KALITE KONTROL TESTI")
    safe_print("=" * 72)
    safe_print("Ana bilgi bankasina yazmaz; v43 dosyasini degistirmez.")
    safe_print("Uyari: Model denetimi otomatik gercek-dogrulama yerine gecmez.")
    try:
        model = get_chat_model()
    except Exception as e:
        safe_print(f"LM Studio kontrol hatasi: {e}")
        safe_print("Server URL'sini ve yuklu sohbet modelini kontrol edin.")
        input("Cikmak icin Enter...")
        return 2

    safe_print(f"Sunucu: {SERVER}")
    safe_print(f"Sohbet modeli: {model}")
    safe_print("Embedding modeli sohbet modeli olarak kullanilmayacak.")
    answer = input("5 izole test notu olusturulsun mu? Devam etmek icin EVET yaz: ").strip()
    if answer != "EVET":
        safe_print("Iptal edildi; dosya uretilmedi.")
        input("Cikmak icin Enter...")
        return 0

    root = BASE_DIR / "GURKAN_AI_TEST_5_NOT"
    run_dir = root / ("calisma_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    run_dir.mkdir(parents=True, exist_ok=False)
    manifest = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "model": model,
        "server": SERVER,
        "main_vault_modified": False,
        "v43_modified": False,
        "items": [],
        "note": "PASS karari otomatik gercek-dogrulama degildir; insan incelemesi zorunludur.",
    }

    for index, title in enumerate(TEST_TOPICS, start=1):
        safe_print(f"\n[{index}/5] {title} — not hazirlaniyor...")
        item = {"title": title, "status": "rejected"}
        try:
            content, meta = make_note(title)
            item.update(meta)
            if not content:
                safe_print("  RED: bos nihai yanit.")
                manifest["items"].append(item)
                continue

            # URL'ler kontrol edilir; ağ/erişim hatası kaynağın sahte olduğunu kanıtlamaz.
            urls = source_urls(content)
            source_results = []
            if CHECK_SOURCE_URLS:
                for url in urls:
                    ok, detail = check_url(url)
                    source_results.append({"url": url, "reachable": ok, "result": detail})
            item["source_urls"] = source_results
            if REQUIRE_SOURCE_URLS and len(urls) < 2:
                item.setdefault("initial_issues", []).append(
                    f"Yeterli kaynak URL'si yok: {len(urls)} (en az 2 gerekli)."
                )
            if REQUIRE_SOURCE_URLS and len(urls) >= 2 and CHECK_SOURCE_URLS:
                reachable = sum(1 for s in source_results if s["reachable"])
                if reachable < 1:
                    item.setdefault("initial_issues", []).append(
                        "Hiçbir kaynak URL'sine erişilemedi; kaynaklar elle doğrulanmalı."
                    )

            safe_print("  Editör kalite kontrolü...")
            review, review_model = review_note(title, content)
            item["review_model"] = review_model
            item["review"] = review

            # Kaydedilmiş taslak yalnızca açıkça etiketlenmiş test klasörüne yazılır.
            filename = slugify(title) + ".md"
            note_path = run_dir / filename
            header = (
                f"<!-- GURKAN AI IZOLASYON TESTI; ana bilgi bankasina aktarilmamistir -->\n"
                f"<!-- Otomatik kalite karari gercek-dogrulama degildir -->\n\n"
            )
            note_path.write_text(header + content + "\n", encoding="utf-8")
            item["file"] = filename

            verdict = review.get("verdict", "REJECT")
            if verdict == "PASS" and not item.get("initial_issues"):
                item["status"] = "PASS_MANUAL_REVIEW_REQUIRED"
                safe_print(f"  Otomatik kontrol PASS; insan incelemesi yine zorunlu. ({len(content)} karakter)")
            else:
                item["status"] = "REVIEW_REQUIRED"
                safe_print(f"  İnceleme gerekli: karar={verdict}; uyarı={len(item.get('initial_issues', []))}")
            manifest["items"].append(item)
        except Exception as e:
            item["status"] = "ERROR"
            item["error"] = f"{type(e).__name__}: {e}"
            manifest["items"].append(item)
            safe_print(f"  HATA: {type(e).__name__}: {e}")

    manifest_path = run_dir / "test_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    pass_count = sum(1 for i in manifest["items"] if i.get("status") == "PASS_MANUAL_REVIEW_REQUIRED")
    safe_print("\n" + "=" * 72)
    safe_print(f"Tamamlandi. Otomatik kontrolden gecen: {pass_count}/5")
    safe_print(f"Test klasoru: {run_dir}")
    safe_print(f"Rapor: {manifest_path}")
    safe_print("Ana bilgi bankasina hicbir not aktarilmadi.")
    safe_print("Kaynak URL'sine erişim, içeriğin doğru olduğunu kanıtlamaz; iddiaları kaynakta elle kontrol edin.")
    safe_print("Bu betik aktarım yapmaz. Aktarım için ayrı ve açık bir insan-onay adımı tasarlanmalıdır.")
    input("Cikmak icin Enter...")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(run())
    except KeyboardInterrupt:
        safe_print("\nKullanici tarafindan durduruldu. Ana bilgi bankasi degistirilmedi.")
        raise SystemExit(130)
