# GURKAN AI - 5 Notluk Izole Test Betigi
# Guvenli test: bilgi_uret_v43.py dosyasini calistirmaz ve ana bilgi bankasina yazmaz.
# Yalnizca bu betigin yanindaki GURKAN_AI_TEST_5_NOT klasorune Markdown notlari yazar.
#
# Kullanim:
#   python GURKAN_AI_5_not_test_guvenli.py
#
# Not: Model ciktisi otomatik olarak dogrulanmis sayilmaz. Kaynaklari ayri kontrol edin.

from pathlib import Path
from datetime import datetime
import json
import re
import time
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parent
OUTPUT_ROOT = ROOT / "GURKAN_AI_TEST_5_NOT"
BASE_URL = "http://localhost:1234/v1"
CHAT_URL = BASE_URL + "/chat/completions"
MODELS_URL = BASE_URL + "/models"

TIMEOUT_SECONDS = 240
MAX_TOKENS = 4096
MIN_CONTENT_CHARS = 500
MAX_RETRIES = 2  # ilk denemeye ek olarak en fazla iki tekrar

TOPICS = [
    {
        "title": "Buyuk dil modeli",
        "slug": "buyuk_dil_modeli",
        "focus": "Buyuk dil modellerinin tanimi, egitimi, token ve baglam penceresi, guclu yonleri, sinirlari ve yerel kullanim senaryolari. Pratik kullanim odakli ol."
    },
    {
        "title": "Derin ogrenme",
        "slug": "derin_ogrenme",
        "focus": "Derin ogrenmenin temel kavramlari, katmanlar, egitim ve dogrulama, kayip fonksiyonu, asiri ogrenme ve kullanim alanlari. Buyuk dil modellerini gereksiz yere tekrarlama."
    },
    {
        "title": "Derin ogrenme yazilimlarinin karsilastirilmasi",
        "slug": "derin_ogrenme_yazilimlari_karsilastirma",
        "focus": "PyTorch, TensorFlow ve Keras'i amac, ogrenme egrisi, ekosistem ve esneklik acisindan karsilastir. Guncel surum veya performans sayisi uydurma."
    },
    {
        "title": "Dil modeli",
        "slug": "dil_modeli",
        "focus": "Dil modelini, olasiliksal sonraki-token tahminini ve n-gram ile sinir agi tabanli yaklasimlarin genel farkini acikla. Buyuk dil modeli notunu tekrarlama."
    },
    {
        "title": "Yapay sinir agi",
        "slug": "yapay_sinir_agi",
        "focus": "Noron, agirlik, bias, aktivasyon, ileri yayilim ve geri yayilim kavramlarini acikla. Derin ogrenme notundaki ayrintilari uzun uzun tekrarlama."
    },
]

SYSTEM_PROMPT = """Sen GURKAN AI bilgi bankasi icin dikkatli teknik yazarsin.
Turkce yaz ve teknik terimleri ilk kullanimda acikla.
Kaynak, URL, kitap, yazar, tarih, istatistik veya surum numarasi uydurma.
Kaynaklar bagimsiz olarak dogrulanamiyorsa bunu acikca belirt.
Kesin olmayan iddialari kesin bilgi gibi yazma; gereksiz tekrar yapma.
Cikti yalnizca Markdown olsun; sohbet girisi veya kod blogu ekleme.
Notun sonunda 'Kaynaklar ve dogrulama' bolumu bulunsun."""

def http_json(url, payload=None):
    headers = {"Accept": "application/json"}
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(
        url, data=data, headers=headers,
        method="POST" if payload is not None else "GET"
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as response:
            raw = response.read().decode("utf-8", errors="replace")
            return json.loads(raw)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {detail[:1200]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"LM Studio API'ye baglanilamadi: {exc.reason}") from exc
    except TimeoutError as exc:
        raise RuntimeError("Istek zaman asimina ugradi.") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError("API gecerli JSON dondurmedi.") from exc

def choose_chat_model(models):
    candidates = []
    for item in models:
        model_id = str(item.get("id", "")).strip()
        low = model_id.lower()
        if not model_id or any(term in low for term in ("embed", "embedding", "rerank")):
            continue
        candidates.append(model_id)
    if not candidates:
        raise RuntimeError(
            "Sohbet modeli bulunamadi. LM Studio'da Qwen3-8B'yi yukleyin; "
            "/v1/models yaniti yalnizca embedding modeli iceriyor olabilir."
        )
    for model_id in candidates:
        if "qwen3-8b" in model_id.lower():
            return model_id
    if len(candidates) == 1:
        return candidates[0]
    print("Birden fazla sohbet modeli bulundu:")
    for i, model_id in enumerate(candidates, 1):
        print(f"  {i}. {model_id}")
    while True:
        answer = input("Kullanilacak modelin numarasini yaz: ").strip()
        if answer.isdigit() and 1 <= int(answer) <= len(candidates):
            return candidates[int(answer) - 1]
        print("Gecerli bir numara gir.")

def build_prompt(topic, attempt):
    retry_note = ""
    if attempt > 0:
        retry_note = (
            "\nONEMLI: Onceki yanit bos veya kesilmisti. Dusunme aciklamasi yazma; "
            "hemen Markdown notunun kendisini uret. Kisa ama eksiksiz bolumler kullan."
        )
    return f"""/no_think
Asagidaki konu icin tek bir bilgi bankasi notu yaz.

Baslik: {topic['title']}
Odak: {topic['focus']}

Markdown yapisi:
# {topic['title']}
## Kisa tanim
## Temel kavramlar
## Nasil calisir?
## Kullanim alanlari
## Sinirlar ve sik karistirilan noktalar
## GURKAN AI acisindan onemi
## Kaynaklar ve dogrulama

Kaynak URL'si uydurma. Kaynaklari bu testte bagimsiz dogrulayamiyorsan su cumleyi ekle:
'Bu testte kaynaklar bagimsiz olarak dogrulanmadi; yayin oncesi resmi dokumantasyonla kontrol edilmeli.'
Yaklasik 500-800 Turkce kelime yaz. Net ve teknik olarak dikkatli ol.
Markdown disinda aciklama yazma.{retry_note}"""

def extract_content(result):
    choices = result.get("choices") or []
    if not choices:
        raise RuntimeError("API yanitinda choices listesi yok.")
    choice = choices[0]
    message = choice.get("message") or {}
    content = message.get("content")
    reasoning = message.get("reasoning_content")
    finish_reason = choice.get("finish_reason")

    if isinstance(content, list):
        content = "".join(
            str(part.get("text", ""))
            for part in content if isinstance(part, dict)
        )
    if not isinstance(content, str):
        content = ""
    content = content.strip()

    if not content:
        details = ["content bos; reasoning_content not metni olarak kullanilmadi."]
        if reasoning:
            details.append("Model dusunme alani dondurdu ama kullanilabilir metin dondurmedi.")
        if finish_reason:
            details.append(f"finish_reason={finish_reason}.")
        if finish_reason == "length":
            details.append("Token siniri dusunme sureci tarafindan tuketilmis olabilir.")
        raise RuntimeError(" ".join(details))

    if finish_reason == "length":
        raise RuntimeError(
            "Yanitta metin var ancak finish_reason=length; kesilmis not kaydedilmedi."
        )
    if len(content) < MIN_CONTENT_CHARS:
        raise RuntimeError(
            f"Yanit cok kisa ({len(content)} karakter); olasi eksik cikti kaydedilmedi."
        )
    return content, finish_reason

def request_note(model_id, topic, attempt):
    # LM Studio / OpenAI uyumlu API'de Qwen3 dusunmesini kapatmayi destekleyen
    # chat_template_kwargs parametresi denenir. Parametre kabul edilmezse ikinci
    # istek ayni guvenlik kontrolleriyle bu parametre olmadan denenebilir.
    base_payload = {
        "model": model_id,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_prompt(topic, attempt)}
        ],
        "temperature": 0.2,
        "max_tokens": MAX_TOKENS,
        "stream": False,
        "chat_template_kwargs": {"enable_thinking": False}
    }
    try:
        result = http_json(CHAT_URL, base_payload)
    except RuntimeError as exc:
        # Yalnizca API'nin bu parametreyi reddetmesi halinde parametresiz dene.
        text = str(exc).lower()
        if "chat_template_kwargs" not in text and "unknown field" not in text and "additional properties" not in text:
            raise
        fallback = dict(base_payload)
        fallback.pop("chat_template_kwargs", None)
        result = http_json(CHAT_URL, fallback)
    return extract_content(result)

def safe_filename(slug):
    return re.sub(r"[^a-zA-Z0-9_-]", "_", slug) + ".md"

def main():
    print("=" * 68)
    print("GURKAN AI - 5 NOTLUK IZOLE TEST")
    print("=" * 68)
    print("Ana bilgi bankasina yazmaz; bilgi_uret_v43.py dosyasini calistirmaz.")
    print("Bos content veya reasoning-only yanitlar not olarak kaydedilmez.")
    print("Kesilmis yanitlar kaydedilmez; basarisiz konular sinirli tekrar dener.")
    print("LM Studio sunucusu ve sohbet modeli kontrol ediliyor...")

    try:
        models_data = http_json(MODELS_URL)
        models = models_data.get("data") or []
        if not models:
            raise RuntimeError("/v1/models bos liste dondurdu.")
        model_id = choose_chat_model(models)
    except Exception as exc:
        print(f"\nBAGLANTI/MODEL HATASI: {exc}")
        input("\nCikmak icin Enter...")
        return

    print(f"Secilen sohbet modeli: {model_id}")
    print(f"Cikti ana klasoru: {OUTPUT_ROOT}")
    print("Her calistirma ayri zaman damgali klasor kullanir; onceki testler ezilmez.")
    confirm = input("\nBes izole test notunu olusturmak icin EVET yaz: ").strip()
    if confirm != "EVET":
        print("Iptal edildi; not uretilmedi.")
        input("\nCikmak icin Enter...")
        return

    run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir = OUTPUT_ROOT / f"calisma_{run_id}"
    output_dir.mkdir(parents=True, exist_ok=False)
    manifest = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "model_id": model_id,
        "base_url": BASE_URL,
        "output_folder": str(output_dir),
        "topics": [],
        "warning": "Model ciktisi bagimsiz olarak dogrulanmamistir; kaynak kontrolu gerekir."
    }

    for index, topic in enumerate(TOPICS, 1):
        print(f"\n[{index}/5] {topic['title']} uretiliyor...")
        last_error = None
        content = None
        finish_reason = None

        for attempt in range(MAX_RETRIES + 1):
            try:
                if attempt:
                    print(f"  Yeniden deneme {attempt}/{MAX_RETRIES}...")
                    time.sleep(2)
                content, finish_reason = request_note(model_id, topic, attempt)
                break
            except Exception as exc:
                last_error = str(exc)
                print(f"  Deneme {attempt + 1} basarisiz: {last_error}")

        if not content:
            manifest["topics"].append({
                "title": topic["title"],
                "status": "error",
                "error": last_error or "Bilinmeyen hata"
            })
            print("  Bu konu kaydedilmedi; sonraki konuya geciliyor.")
            continue

        if not content.startswith("#"):
            content = f"# {topic['title']}\n\n{content}"
        content += (
            "\n\n---\n"
            f"**Test bilgisi:** Model `{model_id}` ile olusturuldu.\n"
            "**Dogrulama:** Bu not otomatik olarak dogrulanmis kabul edilmez.\n"
            "**Kaynak kontrolu:** Ana bilgi bankasina aktarilmadan once kaynaklari bagimsiz dogrula.\n"
        )

        filename = safe_filename(topic["slug"])
        path = output_dir / filename
        try:
            path.write_text(content, encoding="utf-8")
            manifest["topics"].append({
                "title": topic["title"],
                "file": filename,
                "characters": len(content),
                "finish_reason": finish_reason,
                "status": "written"
            })
            print(f"  Kaydedildi: {filename} ({len(content)} karakter)")
        except OSError as exc:
            manifest["topics"].append({
                "title": topic["title"],
                "status": "error",
                "error": f"Dosyaya yazilamadi: {exc}"
            })
            print(f"  DOSYA YAZMA HATASI: {exc}")

    manifest_path = output_dir / "test_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    succeeded = sum(1 for item in manifest["topics"] if item["status"] == "written")
    failed = len(TOPICS) - succeeded
    print(f"\nTamamlandi: {succeeded}/5 not kaydedildi; basarisiz: {failed}.")
    print(f"Cikti klasoru: {output_dir}")
    print(f"Rapor: {manifest_path}")
    print("Ana bilgi bankasina aktarim yapilmadi.")
    print("Bu kod yerel LM Studio ortaminda burada ucundan uca test edilmis degildir.")
    input("\nCikmak icin Enter...")

if __name__ == "__main__":
    main()
