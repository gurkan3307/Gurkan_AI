"""
GURKAN AI - Bilgi bankasi indeksleyici (v2)
Vault'taki notlari anlam vektorlerine cevirir ve indeks/ klasorune kaydeder.
Tekrar calistirinca sadece yeni/degisen notlari isler.

v2 farklari:
 - 'Bilgi' + kaynak kontrollu cekirdek klasorler (10b Ham Alintilar,
   10 Kaynak Kontrollu Bilgiler, 10 Kaynak Kontrollu Olgular) indekslenir.
 - Her not 'yol' (goreli yol) ve 'klasor' bilgisiyle kaydedilir; ayni dosya
   adi iki klasorde olsa da cakismaz.
 - Eski indeks (yalnizca dosya adli kayitlar) otomatik 'Bilgi/<ad>' olarak
   tanınır, 12 bin not yeniden hesaplanmaz.
 - Frontmatter'da kaynak_url / title alanlari da okunur.

Calistirma:  python indeksle_v2.py
"""

import json
import re
from pathlib import Path

import numpy as np

VAULT = Path(r"D:\GURKANUS27 Yapay Zeka\GURKAN_AI_Bilgi_Bankasi")
INDEKS = Path(__file__).parent / "indeks"
MODEL = "intfloat/multilingual-e5-small"   # Turkce destekli, kucuk, CPU'da calisir
MAX_KARAKTER = 1500


def klasorleri_bul():
    """[(klasor_adi, recursive_mi)] dondurur. Adlar tireli/em-dash farkindan etkilenmez."""
    sonuc = []
    for d in sorted(VAULT.iterdir()):
        if not d.is_dir():
            continue
        ad = d.name.casefold()
        if d.name == "Bilgi":
            sonuc.append((d, False))          # eski davranis: alt klasor yok
        elif ad.startswith("10b") or "kaynak kontroll" in ad or d.name == "Sektorel_Bilgi_Bankasi":
            sonuc.append((d, True))
    return sonuc


def _tirnak(s: str) -> str:
    return s.strip().strip('"').strip("'").strip()


def oku(yol: Path):
    """(baslik, url, govde) doner. Frontmatter, ilgili konular ve kaynak satiri temizlenir."""
    ham = yol.read_text(encoding="utf-8-sig")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", ham, re.S)
    fm, govde = (m.group(1), m.group(2)) if m else ("", ham)
    mb = re.search(r"^(?:baslik|title): (.*)$", fm, re.M)
    mk = re.search(r"^(?:kaynak|kaynak_url): (.*)$", fm, re.M)
    mh = re.search(r"^# (.+)$", govde, re.M)
    baslik = _tirnak(mb.group(1)) if mb else (mh.group(1).strip() if mh else yol.stem)
    url = _tirnak(mk.group(1)) if mk else ""
    govde = re.sub(r"## İlgili Konular.*?(?=\*\*Kaynak:\*\*|\Z)", "", govde, flags=re.S)
    govde = re.sub(r"\*\*Kaynak:\*\*.*", "", govde).strip()
    govde = re.sub(r"^# .*\n", "", govde, count=1).strip()
    return baslik, url, govde


def main():
    from sentence_transformers import SentenceTransformer

    klasorler = klasorleri_bul()
    print("Taranacak klasorler:")
    dosyalar = []   # (Path, yol_str, klasor_adi)
    for d, rec in klasorler:
        liste = sorted(d.rglob("*.md") if rec else d.glob("*.md"))
        print(f"  {d.name}: {len(liste)} not")
        for f in liste:
            yol_str = f.relative_to(VAULT).as_posix()
            dosyalar.append((f, yol_str, d.name))

    INDEKS.mkdir(exist_ok=True)
    meta_yol, emb_yol = INDEKS / "meta.json", INDEKS / "emb.npy"

    eski = {}
    if meta_yol.exists() and emb_yol.exists():
        meta = json.loads(meta_yol.read_text(encoding="utf-8"))
        emb = np.load(emb_yol)
        for m, v in zip(meta, emb):
            anahtar = m.get("yol") or ("Bilgi/" + m["dosya"])   # eski kayitlar Bilgi'dendi
            eski[anahtar] = (m, v)

    sonuc = []     # [meta, vektor veya None]
    bekleyen = []  # (sonuc indeksi, metin)
    for f, yol_str, klasor in dosyalar:
        mt = f.stat().st_mtime
        if yol_str in eski and eski[yol_str][0]["mtime"] == mt:
            m, v = eski[yol_str]
            m = dict(m)
            m["yol"], m["klasor"] = yol_str, klasor
            sonuc.append([m, v])
            continue
        baslik, url, govde = oku(f)
        if len(govde) < 30:
            continue
        metin = f"passage: {baslik}\n{govde[:MAX_KARAKTER]}"
        sonuc.append([{"dosya": f.name, "yol": yol_str, "klasor": klasor,
                       "baslik": baslik, "url": url, "mtime": mt}, None])
        bekleyen.append((len(sonuc) - 1, metin))

    print(f"{len(dosyalar)} not bulundu, {len(bekleyen)} tanesi indekslenecek.")
    if bekleyen:
        print("Model yukleniyor (ilk seferde indirilir, yaklasik yarim GB)...")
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
        print("Indekslenecek not yok.")
        return
    np.save(emb_yol, np.vstack([s[1] for s in sonuc]).astype("float32"))
    meta_yol.write_text(json.dumps([s[0] for s in sonuc], ensure_ascii=False), encoding="utf-8")
    print(f"Bitti. Indeksteki toplam not: {len(sonuc)}")


if __name__ == "__main__":
    main()
