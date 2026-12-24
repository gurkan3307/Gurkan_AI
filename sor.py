"""
GURKAN AI - Bilgi bankasına soru sor
Soruya en yakın notları bulur, Qwen3 8B (LM Studio) sadece o notlara bakarak cevaplar.

Önce:       python indeksle.py
Sonra:      python sor.py
"""
import json
import re
import sys

import numpy as np
import requests

from indeksle import INDEKS, MODEL, NOT_KLASORU, oku

LM_URL = "http://localhost:1234/v1/chat/completions"
LM_MODEL = "qwen3-8b"     # LM Studio'daki model adıyla aynı yap
K = 4                     # kaç not bağlama verilsin
NOT_MAX = 1200            # her notun en fazla kaç karakteri


def sor_llm(prompt: str) -> str:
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


def main():
    from sentence_transformers import SentenceTransformer

    if not (INDEKS / "emb.npy").exists():
        sys.exit("Önce şunu çalıştır: python indeksle.py")
    meta = json.loads((INDEKS / "meta.json").read_text(encoding="utf-8"))
    emb = np.load(INDEKS / "emb.npy")

    print("Model yükleniyor...")
    model = SentenceTransformer(MODEL)
    print(f"Hazır. Bilgi bankasında {len(meta)} not var. Çıkmak için q yaz.\n")

    while True:
        soru = input("Soru> ").strip()
        if soru.lower() in ("q", "çık", "cik", "exit"):
            break
        if not soru:
            continue

        qv = model.encode(["query: " + soru], normalize_embeddings=True)[0]
        skor = emb @ qv
        en = np.argsort(-skor)[:K]

        parcalar, kaynaklar = [], []
        for i in en:
            baslik, url, govde = oku(NOT_KLASORU / meta[i]["dosya"])
            parcalar.append(f"### {baslik}\n{govde[:NOT_MAX]}")
            kaynaklar.append((baslik, float(skor[i]), url))

        prompt = (
            "Aşağıdaki bilgi bankası notlarına dayanarak soruyu Türkçe cevapla.\n"
            "KURALLAR:\n"
            "- SADECE notlardaki bilgiyi kullan, kendi bilgini ekleme.\n"
            "- Notlarda cevap yoksa aynen şunu yaz: 'Bilgi bankamda bu konuda yeterli bilgi bulamadım.'\n"
            "- Sayıları, birimleri ve özel adları notta yazıldığı gibi aynen aktar; birim ya da sayıyı düşürme "
            "(örneğin notta 'gramı yaklaşık 700$' yazıyorsa 'gramı' kelimesini koru).\n"
            "- Notlar birbiriyle çelişiyorsa ya da bir cümle mantıksız görünüyorsa bunu belirt, uydurma.\n"
            "- Kısa ve net ol.\n\n"
            "NOTLAR:\n" + "\n\n".join(parcalar) + f"\n\nSORU: {soru}\n\n/no_think"
        )
        try:
            cevap = sor_llm(prompt)
        except Exception as e:
            print(f"LM Studio hatası: {e}\n")
            continue

        print("\n" + cevap + "\n")
        print("Kaynaklar:")
        for b, s, u in kaynaklar:
            print(f" - {b} (benzerlik {s:.2f}) {u}")
        print()


if __name__ == "__main__":
    main()
