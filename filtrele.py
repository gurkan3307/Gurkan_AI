"""
GURKAN AI - Alakasız notları ayıkla

Her notun anlam vektörünü (indeksle.py üretir) aşağıdaki "tutulacak" ve "elenecek" konu
tariflerine karşılaştırır; not hangi gruba daha yakınsa karar o olur.

1) python filtrele.py            -> sadece RAPOR üretir, hiçbir nota dokunmaz
2) python filtrele.py --uygula   -> elenecekleri Bilgi_Elenen klasörüne TAŞIR (silmez)
Geri almak için Bilgi_Elenen içindekileri Bilgi klasörüne geri taşı.
Sonra:  python indeksle.py   (indeksten düşen notlar çıkar)

Aşağıdaki iki listeyi kendi ihtiyacına göre düzenle, sonra raporu yeniden üret.
"""
import argparse
import csv
import json
import re
import shutil
import sys
from pathlib import Path

import numpy as np

from indeksle import INDEKS, MODEL, NOT_KLASORU, VAULT

ELENEN_KLASOR = VAULT / "Bilgi_Elenen"
ELENEN_LISTE = Path(__file__).parent / "elenen.txt"   # bilgi_uret_v3.py bunları tekrar üretmez
RAPOR = Path(__file__).parent / "filtre_rapor.csv"
MARJ = 0.0   # eleme için "elenecek skoru - tutulacak skoru" en az bu kadar olmalı (artırırsan daha az not elenir)

TUTULACAK = {
    "elektrik-elektronik": "elektrik ve elektronik mühendisliği, devre elemanları, güç sistemleri, sinyal işleme, kontrol",
    "yazılım-bilgisayar": "bilgisayar bilimi, yazılım geliştirme, programlama dilleri, algoritmalar, veri yapıları",
    "yapay-zeka": "yapay zekâ, makine öğrenmesi, sinir ağları, veri bilimi, büyük dil modelleri",
    "matematik-fizik": "matematik, fizik, istatistik ve temel bilimler",
    "ekonomi-is": "ekonomi, finans, yatırım, girişimcilik, pazarlama, işletme ve iş dünyası",
    "teknoloji-donanim": "teknoloji, internet, donanım, mikroişlemciler, telekomünikasyon, robotik, otomasyon",
    "muhendislik-enerji": "mühendislik, malzeme bilimi, enerji üretimi, makine ve üretim teknolojileri",
    "kimya-astronomi": "kimya, element ve bileşikler, astronomi, uzay bilimi, gezegenler ve fiziksel olaylar",
    "calisma-hayati": "iş bulma, kariyer, çalışma hayatı, iş hukuku, sözleşmeler ve vergi",
}

ELENECEK = {
    "spor": "futbol kulübü, spor takımı, sporcu, lig, turnuva ve müsabaka",
    "ünlüler-eğlence": "şarkıcı, oyuncu, ünlü kişi biyografisi, film, dizi ve televizyon programı",
    "yerleşim-coğrafya": "köy, ilçe, mahalle, küçük yerleşim yeri, nehir, dağ ve coğrafi bölge",
    "tarih-savaş": "tarihî savaş, krallık, hanedan, antlaşma, imparatorluk ve eski çağlar",
    "din-sanat-edebiyat": "din, mitoloji, edebiyat eseri, resim, müzik albümü ve sanat",
    "doğa-türler": "hayvan ve bitki türleri, biyolojik sınıflandırma ve doğa",
    "siyaset": "siyasi parti, politikacı, seçim, hükümet ve devlet yönetimi",
}


def karar_ver(emb, kat_emb, n_tut, marj=MARJ):
    """Her not için (en yakın kategori no, tutulacak skoru, elenecek skoru, elenecek mi)."""
    skor = emb @ kat_emb.T
    tut = skor[:, :n_tut].max(1)
    ele = skor[:, n_tut:].max(1)
    en = skor.argmax(1)
    return en, tut, ele, (ele - tut) > marj


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--uygula", action="store_true", help="elenecek notları Bilgi_Elenen klasörüne taşı")
    ap.add_argument("--marj", type=float, default=MARJ,
                    help="eleme eşiği; büyüttükçe daha az not elenir (raporda tablo var), örn. 0.02")
    ap.add_argument("--alt-esik", type=float, default=None,
                    help="tutulacak gruba benzerliği bu skorun altında kalan notları da ele (örn. 0.78)")
    a = ap.parse_args()

    if not (INDEKS / "emb.npy").exists():
        sys.exit("Önce şunu çalıştır: python indeksle.py")
    meta = json.loads((INDEKS / "meta.json").read_text(encoding="utf-8"))
    emb = np.load(INDEKS / "emb.npy")
    klasordeki = len(list(NOT_KLASORU.glob("*.md")))
    if klasordeki != len(meta):
        print(f"UYARI: klasörde {klasordeki} not var ama indeks {len(meta)} not içeriyor. "
              "Önce python indeksle.py çalıştır.\n")

    from sentence_transformers import SentenceTransformer
    print("Model yükleniyor...")
    model = SentenceTransformer(MODEL)
    adlar = list(TUTULACAK) + list(ELENECEK)
    tarifler = list(TUTULACAK.values()) + list(ELENECEK.values())
    kv = model.encode(["query: " + t for t in tarifler], normalize_embeddings=True)

    en, tut, ele, ele_mask = karar_ver(emb, kv, len(TUTULACAK), a.marj)
    if a.alt_esik is not None:
        ele_mask = ele_mask | (tut < a.alt_esik)
    fark = ele - tut
    n = len(meta)
    print(f"\nToplam {n} not: {int((~ele_mask).sum())} tutulacak, {int(ele_mask.sum())} elenecek\n")

    print("Elenecekler (kategoriye göre):")
    for k in ELENECEK:
        ids = [i for i in range(n) if ele_mask[i] and adlar[en[i]] == k]
        print(f"  {k}: {len(ids)}")
    print("  (diğer):", sum(1 for i in range(n) if ele_mask[i] and adlar[en[i]] not in ELENECEK))

    print("\nHer elenecek kategoriden en emin 8 örnek:")
    for k in ELENECEK:
        ids = sorted((i for i in range(n) if ele_mask[i] and adlar[en[i]] == k), key=lambda i: -fark[i])[:8]
        print(f"  [{k}] " + ", ".join(meta[i]["baslik"] for i in ids))

    sinirda = sorted(range(n), key=lambda i: abs(fark[i] - a.marj))[:20]
    print(f"\nSeçtiğin eşiğe (--marj {a.marj}) en yakın 20 not, karar için bak:")
    for i in sinirda:
        print(f"  {'ELE ' if ele_mask[i] else 'TUT '} {meta[i]['baslik']}  ({adlar[en[i]]})")

    print("\nMarj ayarına göre kaç not elenir (python filtrele.py --marj X):")
    for m_ in (0.0, 0.01, 0.02, 0.03, 0.05):
        print(f"  --marj {m_}: {int((fark > m_).sum())} not")
    dusuk = sorted((i for i in range(n) if not ele_mask[i]), key=lambda i: tut[i])[:15]
    print("\nTutulacak sayılan ama tutulacak gruba en az benzeyen 15 not:")
    for i in dusuk:
        print(f"  {meta[i]['baslik']}  (skor {tut[i]:.3f}, en yakın: {adlar[en[i]]})")
    p5, p25, p50 = np.percentile(tut, [5, 25, 50])
    print(f"\nTutulacak grubuna benzerlik skoru dağılımı: %5={p5:.3f}  %25={p25:.3f}  %50={p50:.3f}")

    with open(RAPOR, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["baslik", "dosya", "en_yakin_kategori", "tutulacak_skor", "elenecek_skor", "karar"])
        for i in range(n):
            w.writerow([meta[i]["baslik"], meta[i]["dosya"], adlar[en[i]],
                        f"{tut[i]:.3f}", f"{ele[i]:.3f}", "ELE" if ele_mask[i] else "TUT"])
    print(f"\nTam rapor (Excel'de açılır): {RAPOR}")

    if not a.uygula:
        print("Hiçbir nota dokunulmadı. Uygulamak için: python filtrele.py --uygula")
        return

    sayi = int(ele_mask.sum())
    if input(f"\n{sayi} not {ELENEN_KLASOR} klasörüne taşınacak (silinmez). Devam? (e/h) ").strip().lower() != "e":
        print("İptal edildi.")
        return
    ELENEN_KLASOR.mkdir(exist_ok=True)
    isimler, tasinan = [], 0
    for m, ele_mi in zip(meta, ele_mask):
        if not ele_mi:
            continue
        kaynak = NOT_KLASORU / m["dosya"]
        if not kaynak.exists():
            continue
        bas = kaynak.read_text(encoding="utf-8")[:800]
        isimler += [m["baslik"], kaynak.stem]
        mm = re.search(r"^aliases: \[(.*)\]$", bas, re.M)
        if mm:
            isimler += re.findall(r'"([^"]+)"', mm.group(1))
        shutil.move(str(kaynak), str(ELENEN_KLASOR / m["dosya"]))
        tasinan += 1
    with open(ELENEN_LISTE, "a", encoding="utf-8") as f:
        f.write("\n".join(sorted(set(isimler))) + "\n")
    print(f"{tasinan} not taşındı. Şimdi: python indeksle.py")


if __name__ == "__main__":
    main()
