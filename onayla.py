"""
GURKAN AI - Onay hatti (v2.9.9)

Hazirlanan ozet notu, ham Resmi Gazete taslagiyla sayi/tarih duzeyinde karsilastirir,
sonra SENDEN onay ister. Onaylarsan notun durum alanini gunceller ve notu
Bilgi Cekirdegi klasorune (14 - Enerji Mevzuati ... Kaynak Kontrollu) KOPYALAR.

Kullanim:
  python onayla.py "rg_taslaklar\\ozet\\Not Adi.md"
  python onayla.py "Not Adi.md" --taslak "rg_taslaklar\\2026-10-19_....md"   # ham taslagi elle ver
  python onayla.py "Not Adi.md" --sadece-kontrol                            # onay sormadan sadece kontrol

Bu arac anlam/dogruluk denetlemez; yalnizca ozetteki sayi ve tarihlerin ham metinde
bulunup bulunmadigini gosterir. Karsilastirmayi yine sen yaparsin, onayi sen verirsin.
Notlari silmez; hedefte ayni adli not varsa uzerine yazmaz.
"""
import argparse
import re
import shutil
import sys
from datetime import date
from pathlib import Path

BASE = Path(__file__).resolve().parent
TASLAK_DIR = BASE / "rg_taslaklar"

AYLAR = {1: "ocak", 2: "şubat", 3: "mart", 4: "nisan", 5: "mayıs", 6: "haziran",
         7: "temmuz", 8: "ağustos", 9: "eylül", 10: "ekim", 11: "kasım", 12: "aralık"}
YAZI_SAYI = {10: "on", 20: "yirmi", 30: "otuz", 40: "kırk", 50: "elli", 60: "altmış",
             70: "yetmiş", 80: "seksen", 90: "doksan", 100: "yüz"}
TARIH_RE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
SAYI_RE = re.compile(r"\b\d{2,}(?:\.\d{3})*\b")


def tr_kucuk(s: str) -> str:
    return s.replace("İ", "i").replace("I", "ı").lower()


def ayir(metin: str):
    """(frontmatter_dict, frontmatter_ham, govde)"""
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", metin.replace("\r\n", "\n"), re.S)
    if not m:
        return {}, "", metin
    fm = {}
    for satir in m.group(1).split("\n"):
        k, _, v = satir.partition(":")
        if _ and not k.startswith((" ", "-")):
            fm[k.strip()] = v.strip().strip('"')
    return fm, m.group(1), m.group(2)


def ham_bul(kaynak_url: str, ozet_yolu: Path):
    for p in sorted(TASLAK_DIR.glob("*.md")):
        if p.resolve() == ozet_yolu.resolve():
            continue
        fm, _, _ = ayir(p.read_text(encoding="utf-8-sig"))
        if fm.get("kaynak_url") == kaynak_url and fm.get("durum", "").startswith("taslak_otomatik"):
            return p
    return None


def kontrol(ozet_govde: str, ham: str) -> dict:
    """Ozetteki tarih ve sayilari ham metinde arar."""
    ozet = re.sub(r"## Doğrulama notu.*", "", ozet_govde, flags=re.S)  # kendi notumuzu denetleme
    ham_k = tr_kucuk(ham)
    bulunan, yok = [], []

    tarihler = set(TARIH_RE.findall(ozet))
    for g, a, y in sorted(tarihler, key=lambda t: (t[2], t[1], t[0])):
        slash = f"{g}/{a}/{y}"
        yazili = f"{int(g)} {AYLAR.get(int(a), '?')} {y}"
        if slash in ham or yazili in ham_k:
            bulunan.append(slash)
        else:
            yok.append(slash)

    kalan = TARIH_RE.sub(" ", ozet)
    for sayi in sorted(set(SAYI_RE.findall(kalan)), key=lambda x: (len(x), x)):
        n = int(sayi.replace(".", ""))
        if re.search(rf"(?<!\d){re.escape(sayi)}(?!\d)", ham):
            bulunan.append(sayi)
        elif n in YAZI_SAYI and re.search(rf"\b{YAZI_SAYI[n]}\b", ham_k):
            bulunan.append(f"{sayi} (metinde yazıyla: {YAZI_SAYI[n]})")
        else:
            yok.append(sayi)
    return {"bulunan": bulunan, "yok": yok}


def hedef_klasor() -> Path:
    from indeksle_v2 import VAULT   # salt okuma: yalnizca yolu alir
    for d in sorted(VAULT.iterdir()):
        if d.is_dir() and d.name.startswith("14") and "kaynak kontroll" in d.name.casefold():
            return d
    sys.exit("HATA: Vault icinde '14 - Enerji Mevzuati (Kaynak Kontrollu)' klasoru bulunamadi.")


def main():
    ap = argparse.ArgumentParser(description="Ozet notu kontrol et ve onayla")
    ap.add_argument("ozet", help="onaylanacak ozet notun yolu")
    ap.add_argument("--taslak", help="ham taslagin yolu (bos = kaynak_url ile otomatik bul)")
    ap.add_argument("--sadece-kontrol", action="store_true", help="onay sormadan yalnizca kontrol et")
    args = ap.parse_args()

    ozet_yolu = Path(args.ozet)
    if not ozet_yolu.is_file():
        sys.exit(f"HATA: Not bulunamadi: {ozet_yolu}")
    metin = ozet_yolu.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    fm, fm_ham, govde = ayir(metin)
    url = fm.get("kaynak_url", "")
    if not url:
        sys.exit("HATA: Notta kaynak_url yok. Kaynaksiz not onaylanamaz.")

    ham_yolu = Path(args.taslak) if args.taslak else ham_bul(url, ozet_yolu)
    if not ham_yolu or not ham_yolu.is_file():
        sys.exit("HATA: Ham taslak bulunamadi. --taslak ile yolunu ver (rg_takip.py ile cekilmis olmali).")
    ham = ham_yolu.read_text(encoding="utf-8-sig")

    print(f"Not    : {ozet_yolu.name}")
    print(f"Taslak : {ham_yolu.name}")
    print(f"Durum  : {fm.get('durum', '(yok)')}")
    sonuc = kontrol(govde, ham)
    print(f"\nHam metinde bulunan sayı/tarih: {len(sonuc['bulunan'])}")
    if sonuc["yok"]:
        print(f"\nHAM METİNDE BULUNAMADI ({len(sonuc['yok'])}), bunlara bakmadan onaylama:")
        for x in sonuc["yok"]:
            print(f"   - {x}")
        print("   (Hesapladığın bir tarih ya da dönüştürdüğün bir sayı olabilir; yanlış yazılmış da olabilir.)")
    else:
        print("Özetteki tüm tarih ve sayılar ham metinde var.")

    print(f"\nBirincil kaynağı aç ve notu yan yana oku:\n  {url}")
    if args.sadece_kontrol:
        return

    hedef = hedef_klasor() / ozet_yolu.name
    if hedef.exists():
        sys.exit(f"\nHEDEFTE AYNI ADLI NOT VAR, ezmiyorum: {hedef}")
    cevap = input("\nBirincil kaynakla karşılaştırdın ve not doğruysa ONAYLIYORUM yaz: ").strip()
    if cevap != "ONAYLIYORUM":
        print("Onaylanmadı. Hiçbir şey değişmedi.")
        return

    yeni_fm = re.sub(r"(?m)^durum:.*$", "durum: birincil_kaynakla_karsilastirildi", fm_ham, count=1)
    if "karsilastirma_tarihi:" in yeni_fm:
        yeni_fm = re.sub(r"(?m)^karsilastirma_tarihi:.*$", f"karsilastirma_tarihi: {date.today():%Y-%m-%d}", yeni_fm)
    else:
        yeni_fm = re.sub(r"(?m)^(durum:.*)$", rf"\1\nkarsilastirma_tarihi: {date.today():%Y-%m-%d}", yeni_fm, count=1)
    yeni = f"---\n{yeni_fm}\n---\n{govde}"
    hedef.write_text(yeni, encoding="utf-8")
    print(f"\nTamam. Not Bilgi Çekirdeği klasörüne kopyalandı:\n  {hedef}")
    print("Şimdi cmd'de çalıştır:  python indeksle_v2.py")


if __name__ == "__main__":
    main()
