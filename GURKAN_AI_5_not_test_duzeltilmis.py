# GURKAN AI - 5 Notluk Izole Test Betigi (duzeltilmis)
# Yalnizca bu betigin yanindaki GURKAN_AI_TEST_5_NOT klasorune yazar.
# bilgi_uret_v43.py dosyasini calistirmaz ve ana bilgi bankasina yazmaz.
#
# Kullanim: python GURKAN_AI_5_not_test_duzeltilmis.py
# Not: Bu dosyanin yerel LM Studio ortaminda ucundan uca test edildigi iddia edilmez.

from pathlib import Path
from datetime import datetime
import json
import re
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

TOPICS = [
    {
        "title": "Buyuk dil modeli",
        "slug": "buyuk_dil_modeli",
        "focus": "Buyuk dil modellerinin tanimi, egitimi, token ve baglam penceresi, guclu yonleri, sinirlari ve yerel kullanim senaryolari. Pratik kullanim odakli ol."
    },
    {
        "title": "Derin ogrenme",
        "slug": "derin_ogrenme",
        "focus": "Derin ogrenmenin temel kavramlari, katmanlar, egitim ve dogrulama, kayip fonksiyonu, asiri ogrenme ve kullanim alanlari. LLM ayrintilarini gereksiz yere tekrarlama."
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
Notun sonunda 'Kaynaklar ve dogrulama' bolumu bulunsun.
"""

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
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {detail[:1000]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"LM Studio API'ye baglanilamadi: {exc.reason}") from exc
    except TimeoutError as exc:
        raise RuntimeError("Istek zaman asimina ugradi.") from exc

def choose_chat_model(models):
    """Embedding modellerini atla; Qwen3-8B varsa onu tercih et."""
    candidates = []
    for item in models:
        model_id = str(item.get("id", "")).strip()
        low = model_id.lower()
        if not model_id:
            continue
        if any(term in low for term in ("embed", "embedding", "rerank")):
            continue
        candidates.append(model_id)

    if not candidates:
        raise RuntimeError(
            "Sohbet modeli bulunamadi. /v1/models yalnizca embedding modeli "
            "gosteriyor olabilir. LM Studio'da Qwen3-8B modelinin yuklu oldugunu kontrol et."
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

def build_prompt(topic):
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
Markdown disinda aciklama yazma."""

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
        # Bazi uyumlu API'ler metni parcalar halinde dondurebilir.
        content = "".join(
            part.get("text", "") for part in content if isinstance(part, dict)
        )
    if not isinstance(content, str):
        content = ""
    content = content.strip()

    if not content:
        details = []
        if reasoning:
            details.append(
                "reasoning_content var ancak kullanilabilir content bos. "
                "Dusunme metni not olarak kaydedilmedi."
            )
        else:
            details.append("content ve reasoning_content bos.")
        if finish_reason:
            details.append(f"finish_reason={finish_reason}.")
        if finish_reason == "length":
            details.append(
                "Token butcesi dusunme sureci tarafindan tuketilmis olabilir; "
                "LM Studio'da Qwen3 dusunme ayarini ve token limitini kontrol et."
            )
        raise RuntimeError(" ".join(details))

    if finish_reason == "length":
        raise RuntimeError(
            "Yanitta metin var ancak finish_reason=length; eksik not kaydedilmedi. "
            "Token limitini artir veya modelin dusunme modunu kapat."
        )

    if len(content) < MIN_CONTENT_CHARS:
        raise RuntimeError(
            f"Yaniti cok kisa ({len(content)} karakter); olasi eksik cikti kaydedilmedi."
        )

    return content, finish_reason

def main():
    print("=" * 64)
    print("GURKAN AI - 5 NOTLUK IZOLE TEST (DUZELTILMIS)")
    print("=" * 64)
    print("Ana bilgi bankasina yazilmaz; v43 betigi calistirilmaz.")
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
    print(f"Embedding modeli sohbet modeli olarak secilmez.")
    print(f"Cikti: {OUTPUT_ROOT}")
    print("Her calistirma ayri zaman damgali alt klasor kullanir; eski test ciktisi ezilmez.")
    print("Bos/eksik yanitlar kaydedilmeyecek. reasoning_content not metni olarak kullanilmayacak.")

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
        payload = {
            "model": model_id,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_prompt(topic)}
            ],
            "temperature": 0.2,
            "max_tokens": MAX_TOKENS,
            "stream": False
        }
        try:
            result = http_json(CHAT_URL, payload)
            content, finish_reason = extract_content(result)
            if not content.startswith("#"):
                content = f"# {topic['title']}\n\n{content}"
            content += (
                "\n\n---\n"
                f"**Test bilgisi:** Model `{model_id}` ile olusturuldu.\n"
                "**Dogrulama:** Bu not otomatik olarak dogrulanmis kabul edilmez.\n"
                "**Kaynak kontrolu:** Ana bilgi bankasina aktarilmadan once kaynaklari bagimsiz dogrula.\n"
            )
            filename = re.sub(r"[^a-zA-Z0-9_-]", "_", topic["slug"]) + ".md"
            path = output_dir / filename
            path.write_text(content, encoding="utf-8")
            manifest["topics"].append({
                "title": topic["title"],
                "file": filename,
                "characters": len(content),
                "finish_reason": finish_reason,
                "status": "written"
            })
            print(f"  Kaydedildi: {filename} ({len(content)} karakter)")
        except Exception as exc:
            manifest["topics"].append({
                "title": topic["title"],
                "status": "error",
                "error": str(exc)
            })
            print(f"  HATA: {exc}")
            print("  Bu konu kaydedilmedi; sonraki konu deneniyor.")

    (output_dir / "test_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    succeeded = sum(1 for item in manifest["topics"] if item["status"] == "written")
    print(f"\nTamamlandi: {succeeded}/5 not kaydedildi.")
    print(f"Cikti klasoru: {output_dir}")
    print("Bu dosya ana bilgi bankasina not kopyalamaz ve bilgi_uret_v43.py dosyasini degistirmez.")
    print("Kodun sozdizimi kontrol edilebilir; gercek model kalitesi bu ortamda test edilmis sayilmaz.")
    input("\nCikmak icin Enter...")

if __name__ == "__main__":
    main()
