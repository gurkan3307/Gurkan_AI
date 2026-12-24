# GURKAN AI - 5 Notluk Izole Test Betigi
# Guvenlik: mevcut bilgi bankasina yazmaz. Ciktiyi bu betigin yanindaki
# GURKAN_AI_TEST_5_NOT klasorune yazar. bilgi_uret_v43.py dosyasini calistirmaz.
#
# Gereksinim: LM Studio Local Server acik, varsayilan adres http://localhost:1234
# Kullanim: python GURKAN_AI_5_not_test.py

from pathlib import Path
from datetime import datetime
import json
import re
import sys
import urllib.request
import urllib.error

ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "GURKAN_AI_TEST_5_NOT"
BASE_URL = "http://localhost:1234/v1"
CHAT_URL = BASE_URL + "/chat/completions"
MODELS_URL = BASE_URL + "/models"
TIMEOUT_SECONDS = 180

TOPICS = [
    {
        "title": "Buyuk dil modeli",
        "slug": "buyuk_dil_modeli",
        "focus": "Buyuk dil modellerinin tanimi, nasil egitildigi, token ve baglam penceresi kavramlari, guclu yonleri, sinirlari ve yerel kullanim senaryolari. Dil modeli konusunu genel ve kisa tanimda birak; bu notta LLM mimarisi ve pratik kullanim odakli ol."
    },
    {
        "title": "Derin ogrenme",
        "slug": "derin_ogrenme",
        "focus": "Derin ogrenmenin temel kavramlari, katmanlar, egitim ve dogrulama, kayip fonksiyonu, asiri ogrenme ve temel kullanim alanlari. Buyuk dil modellerinin ayrintilarini diger nota birak."
    },
    {
        "title": "Derin ogrenme yazilimlarinin karsilastirilmasi",
        "slug": "derin_ogrenme_yazilimlari_karsilastirma",
        "focus": "PyTorch, TensorFlow ve Keras'i amac, ogrenme egrisi, ekosistem, esneklik ve yaygin kullanim acisindan karsilastir. Guncel surum veya performans sayisi uydurma; kaynak yoksa surumden bagimsiz nitel karsilastirma yap ve bunu belirt."
    },
    {
        "title": "Dil modeli",
        "slug": "dil_modeli",
        "focus": "Dil modelinin genel kavramini, olasiliksal sonraki-token tahminini ve n-gram ile sinir agi tabanli yaklasimlar arasindaki genel farki acikla. Buyuk dil modeli notunu tekrar etme; kapsam ve terminoloji odakli kisa temel not olsun."
    },
    {
        "title": "Yapay sinir agi",
        "slug": "yapay_sinir_agi",
        "focus": "Yapay sinir aginin noron, agirlik, bias, aktivasyon, ileri yayilim ve geri yayilim kavramlarini acikla. Derin ogrenme notundaki egitim ayrintilarini uzun uzun tekrarlama."
    },
]

SYSTEM_PROMPT = """Sen GURKAN AI bilgi bankasi icin dikkatli teknik yazar olarak calisiyorsun.
Kurallar:
- Turkce yaz; teknik terimleri ilk gectigi yerde acikla.
- Bilmedigin kaynak, URL, kitap, makale, yazar, tarih, istatistik veya surum numarasi uydurma.
- Kaynaklari dogrulayamiyorsan 'Kaynak dogrulamasi gerekli' de ve kaynak alanini bos/aday olarak isaretle.
- Kesin olmayan iddialari kesin bilgi gibi yazma.
- Ayni tanimi farkli cumlelerle tekrarlama.
- Guvenlik, sinirlar ve yanlis kullanim riskleri varsa kisaca belirt.
- Cikti Markdown olsun; JSON, kod blogu veya sohbet girisi verme.
- Notun sonunda 'Kaynaklar ve dogrulama' bolumu olsun. Dogrulanmamis kaynak uydurmak yasaktir.
"""

def http_json(url, payload=None):
    headers = {"Accept": "application/json"}
    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code}: {detail[:1200]}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"LM Studio API'ye baglanilamadi: {e.reason}") from e
    except TimeoutError as e:
        raise RuntimeError("Istek zaman asimina ugradi.") from e

def safe_filename(slug):
    return re.sub(r"[^a-zA-Z0-9_-]", "_", slug) + ".md"

def build_prompt(topic):
    return f"""Asagidaki konu icin tek bir bilgi bankasi notu yaz.

Konu basligi: {topic['title']}
Odak ve kapsam: {topic['focus']}

Istenen yapi:
# {topic['title']}
## Kisa tanim
## Temel kavramlar
## Nasil calisir?
## Kullanim alanlari
## Sinirlar ve sik karistirilan noktalar
## GURKAN AI acisindan onemi
## Kaynaklar ve dogrulama

Kaynaklar ve dogrulama bolumunde yalnizca gercekten emin oldugun, dogrudan kaynak olarak tanimlayabildigin kaynaklari ver. Kaynaklari bu oturumda dogrulayamiyorsan acikca 'Bu testte kaynaklar bagimsiz olarak dogrulanmadi; yayin oncesi resmi dokumantasyonla kontrol edilmeli.' yaz. Kaynak URL'si uydurma.
Yaklasik 500-800 Turkce kelime hedefle. Net, faydali, teknik olarak dikkatli ol. Markdown disinda aciklama yazma."""

def main():
    print("=" * 64)
    print("GURKAN AI - 5 NOTLUK IZole TEST")
    print("=" * 64)
    print("Hedef: 5 ayri Markdown notu; yalnizca test klasorune yazilir.")
    print("Mevcut bilgi bankasi ve v43 dosyasi degistirilmeyecek.")
    print("\nLM Studio sunucusu kontrol ediliyor...")

    try:
        models_data = http_json(MODELS_URL)
    except Exception as exc:
        print(f"\nBAGLANTI HATASI: {exc}")
        print("LM Studio'da Local Server'in http://localhost:1234 adresinde calistigini kontrol et.")
        input("\nCikmak icin Enter...")
        return

    models = models_data.get("data", [])
    if not models:
        print("HATA: /v1/models yaniti bos. LM Studio'da bir modelin yuklu oldugunu kontrol et.")
        input("\nCikmak icin Enter...")
        return

    model_id = models[0].get("id")
    print(f"Sunucuya baglandi. Model: {model_id}")
    print("\nBu betik yalnizca test klasorune yeni dosyalar yazar.")
    print("Modelin ciktilari otomatik olarak dogru kabul edilmez; kaynaklar sonradan incelenmelidir.")
    confirm = input("\nBes test notunu simdi olusturmak icin EVET yaz: ").strip()
    if confirm != "EVET":
        print("Iptal edildi. Hicbir not uretilmedi.")
        input("\nCikmak icin Enter...")
        return

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "model_id": model_id,
        "base_url": BASE_URL,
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
            "max_tokens": 1600,
            "stream": False
        }
        try:
            result = http_json(CHAT_URL, payload)
            content = result["choices"][0]["message"]["content"].strip()
            if not content:
                raise RuntimeError("Model bos yanit dondurdu.")
            if not content.startswith("#"):
                content = f"# {topic['title']}\n\n" + content
            content += (
                "\n\n---\n"
                f"**Test bilgisi:** Model `{model_id}` ile olusturuldu. "
                "Bu icerik otomatik olarak dogrulanmis kabul edilmez.\n"
                "**Kaynak kontrolu:** Yayin veya ana bilgi bankasina aktarma oncesinde kaynaklari bagimsiz dogrula.\n"
            )
            out_path = OUTPUT_DIR / safe_filename(topic["slug"])
            out_path.write_text(content, encoding="utf-8")
            manifest["topics"].append({
                "title": topic["title"],
                "file": out_path.name,
                "characters": len(content),
                "status": "written"
            })
            print(f"  Kaydedildi: {out_path.name} ({len(content)} karakter)")
        except Exception as exc:
            manifest["topics"].append({
                "title": topic["title"],
                "status": "error",
                "error": str(exc)
            })
            print(f"  HATA: {exc}")
            print("  Diger test konularina devam ediliyor.")

    (OUTPUT_DIR / "test_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    succeeded = sum(1 for x in manifest["topics"] if x["status"] == "written")
    print(f"\nTamamlandi: {succeeded}/5 not test klasorune yazildi.")
    print(f"Cikti klasoru: {OUTPUT_DIR}")
    print("Bu betik ana bilgi bankasina not kopyalamaz veya v43'ü degistirmez.")
    print("Uretilen notlarin dogrulugu ve kaynaklari ayrica kontrol edilmelidir.")
    input("\nCikmak icin Enter...")

if __name__ == "__main__":
    main()
