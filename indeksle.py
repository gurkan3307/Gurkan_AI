"""
GURKAN AI - Bilgi bankası indeksleyici
Vault'taki notları anlam vektörlerine çevirir ve indeks/ klasörüne kaydeder.
Tekrar çalıştırınca sadece yeni/değişen notları işler.

Kurulum (venv aktifken):  pip install sentence-transformers numpy
Çalıştırma:               python indeksle.py
"""
import json
import re
from pathlib import Path

import numpy as np

VAULT = Path(r"D:\GURKANUS27 Yapay Zeka\GURKAN_AI_Bilgi_Bankasi")
NOT_KLASORU = VAULT / "Bilgi"
INDEKS = Path(__file__).parent / "indeks"
MODEL = "intfloat/multilingual-e5-small"   # Türkçe destekli, küçük, CPU'da çalışır
MAX_KARAKTER = 1500


def oku(yol: Path):
    """(baslik, url, govde) döndürür. Frontmatter, ilgili konular ve kaynak satırı temizlenir."""
    ham = yol.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", ham, re.S)
    fm, govde = (m.group(1), m.group(2)) if m else ("", ham)
    mb = re.search(r"^baslik: (.*)$", fm, re.M)
    mk = re.search(r"^kaynak: (.*)$", fm, re.M)
    baslik = mb.group(1).strip() if mb else yol.stem
    url = mk.group(1).strip() if mk else ""
    govde = re.sub(r"## İlgili Konular.*?(?=\*\*Kaynak:\*\*|\Z)", "", govde, flags=re.S)
    govde = re.sub(r"\*\*Kaynak:\*\*.*", "", govde).strip()
    govde = re.sub(r"^# .*\n", "", govde, count=1).strip()
    return baslik, url, govde


def main():
    from sentence_transformers import SentenceTransformer

    dosyalar = sorted(NOT_KLASORU.glob("*.md"))
    INDEKS.mkdir(exist_ok=True)
    meta_yol, emb_yol = INDEKS / "meta.json", INDEKS / "emb.npy"

    eski = {}
    if meta_yol.exists() and emb_yol.exists():
        meta = json.loads(meta_yol.read_text(encoding="utf-8"))
        emb = np.load(emb_yol)
        for m, v in zip(meta, emb):
            eski[m["dosya"]] = (m, v)

    sonuc = []     # [meta, vektör veya None]
    bekleyen = []  # (sonuc indeksi, metin)
    for f in dosyalar:
        mt = f.stat().st_mtime
        if f.name in eski and eski[f.name][0]["mtime"] == mt:
            sonuc.append(list(eski[f.name]))
            continue
        baslik, url, govde = oku(f)
        if len(govde) < 30:
            continue
        metin = f"passage: {baslik}\n{govde[:MAX_KARAKTER]}"
        sonuc.append([{"dosya": f.name, "baslik": baslik, "url": url, "mtime": mt}, None])
        bekleyen.append((len(sonuc) - 1, metin))

    print(f"{len(dosyalar)} not bulundu, {len(bekleyen)} tanesi indekslenecek.")
    if bekleyen:
        print("Model yükleniyor (ilk seferde indirilir, yaklaşık yarım GB)...")
        model = SentenceTransformer(MODEL)
        vek = model.encode(
            [m for _, m in bekleyen],
            batch_size=32,
            normalize_embeddings=True,
            show_progress_bar=True,
        )
        for (i, _), v in zip(bekleyen, vek):
            sonuc[i][1] = v

    if not sonuc:
        print("İndekslenecek not yok.")
        return
    np.save(emb_yol, np.vstack([s[1] for s in sonuc]).astype("float32"))
    meta_yol.write_text(json.dumps([s[0] for s in sonuc], ensure_ascii=False), encoding="utf-8")
    print(f"Bitti. İndeksteki toplam not: {len(sonuc)}")


if __name__ == "__main__":
    main()
