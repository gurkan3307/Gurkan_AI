"""
GURKAN AI - Bilgi modulu (kaynakli cevap araci)

Jarvis ya da baska bir script bu dosyayi import eder:

    from gurkan_bilgi import cevapla, ara
    sonuc = cevapla("Teknisyen kac kW'a kadar proje hazirlayabilir?")
    print(sonuc["cevap"])
    for k in sonuc["kaynaklar"]:
        print(k["klasor"], k["baslik"], k["url"], k["skor"])

Tek basina test icin:  python gurkan_bilgi.py

Not: indeksle_v2.py ayni klasorde olmali, indeks/ klasoru onunla olusur.
Model ve indeks ilk cagrida bir kere yuklenir, sonraki cagrilar hizlidir.
"""
import json
import re
from functools import lru_cache

import numpy as np
import requests

from indeksle_v2 import INDEKS, MODEL, VAULT, oku

LM_URL = "http://localhost:1234/v1/chat/completions"
LM_MODEL = "qwen3-8b"      # LM Studio'daki model adiyla ayni olmali
K = 4                      # kac not baglama verilsin
NOT_MAX = 2000             # her notun LLM'e giden en fazla karakteri
BONUS = 0.03               # Bilgi disindaki (kaynak kontrollu) klasorlere siralama avantaji; 0 = kapali
YETERSIZ = "Bilgi bankamda bu konuda yeterli bilgi bulamadım."


@lru_cache(maxsize=1)
def _yukle():
    """Indeksi ve modeli bir kere yukler."""
    from sentence_transformers import SentenceTransformer

    meta_yol, emb_yol = INDEKS / "meta.json", INDEKS / "emb.npy"
    if not (meta_yol.exists() and emb_yol.exists()):
        raise FileNotFoundError("Indeks yok. Once: python indeksle_v2.py")
    meta = json.loads(meta_yol.read_text(encoding="utf-8"))
    emb = np.load(emb_yol)
    bonus = np.array(
        [0.0 if m.get("klasor", "Bilgi") == "Bilgi" else BONUS for m in meta],
        dtype="float32",
    )
    model = SentenceTransformer(MODEL)
    return meta, emb, bonus, model


def ara(soru: str, k: int = K) -> list:
    """Soruya en yakin k notu dondurur (LLM cagirmaz)."""
    meta, emb, bonus, model = _yukle()
    qv = model.encode(["query: " + soru], normalize_embeddings=True)[0]
    skor = emb @ qv
    en = np.argsort(-(skor + bonus))[:k]
    sonuc = []
    for i in en:
        yol = meta[i].get("yol") or ("Bilgi/" + meta[i]["dosya"])
        baslik, url, govde = oku(VAULT / yol)
        sonuc.append({
            "baslik": baslik,
            "url": url,
            "klasor": meta[i].get("klasor", "Bilgi"),
            "yol": yol,
            "skor": float(skor[i]),
            "govde": govde,
        })
    return sonuc


def _llm(prompt: str) -> str:
    r = requests.post(
        LM_URL,
        json={
            "model": LM_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.1,
            "max_tokens": 700,
        },
        timeout=300,
    )
    r.raise_for_status()
    cevap = r.json()["choices"][0]["message"]["content"]
    return re.sub(r"<think>.*?</think>", "", cevap, flags=re.DOTALL).strip()


def _prompt(soru: str, notlar: list) -> str:
    parcalar = [f"### {n['baslik']}\n{n['govde'][:NOT_MAX]}" for n in notlar]
    return (
        "Aşağıdaki bilgi bankası notlarına dayanarak soruyu Türkçe cevapla.\n"
        "KURALLAR:\n"
        "- SADECE notlardaki bilgiyi kullan, kendi bilgini ekleme.\n"
        f"- Notlarda cevap yoksa aynen şunu yaz: '{YETERSIZ}'\n"
        "- Sayıları, birimleri ve özel adları notta yazıldığı gibi aynen aktar; birim ya da sayıyı düşürme.\n"
        "- Notlar birbiriyle çelişiyorsa ya da bir cümle mantıksız görünüyorsa bunu belirt, uydurma.\n"
        "- Kısa ve net ol.\n\n"
        "NOTLAR:\n" + "\n\n".join(parcalar) + f"\n\nSORU: {soru}\n\n/no_think"
    )


def cevapla(soru: str, k: int = K) -> dict:
    """
    {"cevap": str | None, "kaynaklar": [...], "hata": str | None} dondurur.
    LM Studio kapaliysa cevap None olur, kaynaklar yine gelir.
    """
    notlar = ara(soru, k)
    kaynaklar = [{x: n[x] for x in ("baslik", "url", "klasor", "yol", "skor")} for n in notlar]
    try:
        cevap = _llm(_prompt(soru, notlar))
        hata = None
    except Exception as e:  # LM Studio kapali vb.
        cevap, hata = None, str(e)
    return {"cevap": cevap, "kaynaklar": kaynaklar, "hata": hata}


def main():
    print("Model yukleniyor...")
    meta, _, _, _ = _yukle()
    print(f"Hazir. {len(meta)} not var. Cikmak icin q yaz.\n")
    while True:
        soru = input("Soru> ").strip()
        if soru.lower() in ("q", "çık", "cik", "exit"):
            break
        if not soru:
            continue
        s = cevapla(soru)
        print("\n" + (s["cevap"] or f"LM Studio hatasi: {s['hata']}") + "\n")
        print("Kaynaklar:")
        for k in s["kaynaklar"]:
            print(f" - [{k['klasor']}] {k['baslik']} (benzerlik {k['skor']:.2f}) {k['url']}")
        print()


if __name__ == "__main__":
    main()
