"""
GURKAN AI - Bilgi Bankası üretici
Akış: konular.txt -> Vikipedi'den metin çek -> LM Studio (Qwen3 8B) o metinden not yazar
      -> Obsidian vault'una .md olarak kaydeder (kaynak URL'li)

Kurulum (venv aktifken):  pip install requests
Çalıştırma:               python bilgi_uret.py
"""
import re
import sys
import time
from datetime import date
from pathlib import Path

import requests

# ---------------- AYARLAR ----------------
VAULT = Path(r"D:\GURKANUS27 Yapay Zeka\GURKAN_AI_Bilgi_Bankasi")
NOT_KLASORU = VAULT / "Bilgi"
KONU_DOSYASI = Path(__file__).parent / "konular.txt"

WIKI_DIL = "tr"                                   # Türkçe Vikipedi
LM_URL = "http://localhost:1234/v1/chat/completions"
MODEL = "qwen3-8b"                                # LM Studio'daki model adıyla aynı yap
MAX_KAYNAK_KARAKTER = 6000                        # modele verilecek maksimum metin
BEKLEME = 1.0                                     # Vikipedi'ye nazik olmak için saniye
# -----------------------------------------

HEADERS = {"User-Agent": "GurkanAI-BilgiBankasi/0.1 (kisisel egitim projesi)"}


def dosya_adi(baslik: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "-", baslik).strip()


def vikipedi_cek(konu: str):
    """(baslik, metin, url) döndürür; bulunamazsa None."""
    r = requests.get(
        f"https://{WIKI_DIL}.wikipedia.org/w/api.php",
        params={
            "action": "query",
            "format": "json",
            "prop": "extracts|info",
            "explaintext": 1,
            "exsectionformat": "plain",
            "inprop": "url",
            "redirects": 1,
            "titles": konu,
        },
        headers=HEADERS,
        timeout=30,
    )
    r.raise_for_status()
    sayfalar = r.json()["query"]["pages"]
    sayfa = next(iter(sayfalar.values()))
    if "missing" in sayfa or not sayfa.get("extract"):
        return None
    return sayfa["title"], sayfa["extract"], sayfa["fullurl"]


def not_uret(baslik: str, metin: str) -> str:
    metin = metin[:MAX_KAYNAK_KARAKTER]
    prompt = (
        f"Aşağıda '{baslik}' konulu bir Vikipedi metni var. Bu metne dayanarak Türkçe bir bilgi notu yaz.\n"
        "KURALLAR:\n"
        "- SADECE metindeki bilgileri kullan, kendi bilgini ekleme, tahmin yürütme.\n"
        "- Metinde olmayan bir şeyi yazma.\n"
        "- Format: önce 2-3 cümlelik '## Özet', sonra '## Önemli Noktalar' altında madde madde 5-10 kısa bilgi.\n"
        "- Başka açıklama, giriş veya sonuç yazma.\n\n"
        f"METİN:\n{metin}\n\n/no_think"
    )
    r = requests.post(
        LM_URL,
        json={
            "model": MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
            "max_tokens": 900,
        },
        timeout=300,
    )
    r.raise_for_status()
    cevap = r.json()["choices"][0]["message"]["content"]
    # Qwen3 bazen <think>...</think> bloğu üretir, temizle
    cevap = re.sub(r"<think>.*?</think>", "", cevap, flags=re.DOTALL).strip()
    return cevap


def kaydet(baslik: str, govde: str, url: str):
    yol = NOT_KLASORU / f"{dosya_adi(baslik)}.md"
    icerik = (
        "---\n"
        f"baslik: {baslik}\n"
        f"kaynak: {url}\n"
        f"tarih: {date.today().isoformat()}\n"
        "uretim: otomatik (Qwen3 8B, kaynak metinden)\n"
        "---\n\n"
        f"# {baslik}\n\n"
        f"{govde}\n\n"
        f"**Kaynak:** [{WIKI_DIL.upper()} Vikipedi]({url})\n"
    )
    yol.write_text(icerik, encoding="utf-8")


def main():
    if not KONU_DOSYASI.exists():
        sys.exit(f"Konu dosyası yok: {KONU_DOSYASI}")
    NOT_KLASORU.mkdir(parents=True, exist_ok=True)

    konular = [k.strip() for k in KONU_DOSYASI.read_text(encoding="utf-8").splitlines() if k.strip()]
    print(f"{len(konular)} konu var.\n")

    basarili = atlanan = hatali = 0
    for i, konu in enumerate(konular, 1):
        # Daha önce üretilmişse atla (kaldığı yerden devam)
        if (NOT_KLASORU / f"{dosya_adi(konu)}.md").exists():
            atlanan += 1
            print(f"[{i}/{len(konular)}] atla (var): {konu}")
            continue
        try:
            sonuc = vikipedi_cek(konu)
            if sonuc is None:
                hatali += 1
                print(f"[{i}/{len(konular)}] Vikipedi'de yok: {konu}")
                continue
            baslik, metin, url = sonuc
            govde = not_uret(baslik, metin)
            if len(govde) < 50:
                hatali += 1
                print(f"[{i}/{len(konular)}] boş çıktı: {konu}")
                continue
            kaydet(baslik, govde, url)
            basarili += 1
            print(f"[{i}/{len(konular)}] OK: {baslik}")
        except Exception as e:  # tek hata tüm işi durdurmasın
            hatali += 1
            print(f"[{i}/{len(konular)}] HATA ({konu}): {e}")
        time.sleep(BEKLEME)

    print(f"\nBitti. Başarılı: {basarili} | Atlanan: {atlanan} | Hatalı: {hatali}")


if __name__ == "__main__":
    main()
