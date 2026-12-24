"""
GURKAN AI - Degerlendirme araci (v3.0 test seti)

test_sorular.csv'deki sorulari Bilgi Cekirdegi uzerinden calistirir ve olcer:
  - ARAMA : beklenen kaynak ilk k notun icinde mi? (LM Studio gerekmez, hizli)
  - CEVAP : (--llm ile) cevap beklenen ifadeleri iceriyor mu? negatiflerde "bilgi yok" diyor mu?

SALT OKUNUR: vault'a, indekse ya da mevcut hicbir dosyaya yazmaz.
Yalnizca yeni bir sonuc dosyasi uretir: degerlendirme_sonuc.csv

Kullanim:
  python degerlendir.py            # sadece arama kontrolu
  python degerlendir.py --llm      # arama + cevap (LM Studio acik olmali)
  python degerlendir.py --k 4 --csv test_sorular.csv

Sinirlar:
  - Test, sistemin NOTLARDA YAZANI bulup soylemesini olcer; notun kendisinin dogru oldugunu
    kanitlamaz (o is onay hattinin isi).
  - --llm modu gurkan_bilgi.cevapla'nin prompt'unu kullanir; Jarvis'in kendi prompt'u biraz farkli,
    bu yuzden Jarvis'te tek tek elle sorup karsilastirmak yine gerekir.
  - Cevap kontrolu metin eslestirmesidir; dogru ama farkli yazilmis cevabi "basarisiz" sayabilir.
    Basarisiz satirlari sonuc dosyasinda kendin oku.
"""
import argparse
import csv
from pathlib import Path

BASE = Path(__file__).resolve().parent
SONUC = BASE / "degerlendirme_sonuc.csv"


def tr_kucuk(s: str) -> str:
    return s.replace("İ", "i").replace("I", "ı").lower()


def ifade_kontrol(metin: str, kural: str):
    """kural: ';' ile VE, '|' ile VEYA. Donus: (gecti, eksik_liste)"""
    m = tr_kucuk(metin)
    eksik = []
    for parca in [p for p in kural.split(";") if p.strip()]:
        secenekler = [tr_kucuk(x.strip()) for x in parca.split("|") if x.strip()]
        if not any(x in m for x in secenekler):
            eksik.append(parca.strip())
    return (not eksik), eksik


def main():
    ap = argparse.ArgumentParser(description="Bilgi Cekirdegi degerlendirmesi")
    ap.add_argument("--csv", default=str(BASE / "test_sorular.csv"))
    ap.add_argument("--k", type=int, default=4, help="aramada bakilacak not sayisi")
    ap.add_argument("--llm", action="store_true", help="cevaplari da uret ve kontrol et")
    args = ap.parse_args()

    from gurkan_bilgi import ara, cevapla   # salt okuma

    with open(args.csv, "r", encoding="utf-8-sig", newline="") as f:
        sorular = list(csv.DictReader(f))

    sonuclar = []
    arama_ok = arama_toplam = cevap_ok = cevap_toplam = 0
    print(f"{len(sorular)} soru, k={args.k}, mod: {'arama + cevap' if args.llm else 'sadece arama'}\n")
    print(f"{'ID':<5}{'TUR':<9}{'ARAMA':<16}{'CEVAP':<8}SORU")

    for r in sorular:
        soru, ipucu = r["soru"], r["beklenen_kaynak"].strip()
        notlar = ara(soru, args.k)
        ust_skor = notlar[0]["skor"] if notlar else 0.0

        sira = "-"
        if ipucu:
            arama_toplam += 1
            for i, n in enumerate(notlar, 1):
                if tr_kucuk(ipucu) in tr_kucuk(f"{n['baslik']} {n['url']} {n['yol']}"):
                    sira = str(i)
                    break
            ok_arama = sira != "-"
            arama_ok += ok_arama
            arama_etiket = f"{'OK' if ok_arama else 'YOK'} (sıra {sira})"
        else:
            arama_etiket = f"-  (skor {ust_skor:.2f})"

        cevap_metni, cevap_etiket, eksik = "", "-", []
        if args.llm:
            s = cevapla(soru, args.k)
            cevap_metni = s["cevap"] or f"[LM hatasi: {s['hata']}]"
            ok_cevap, eksik = ifade_kontrol(cevap_metni, r["beklenen_ifadeler"]) if s["cevap"] else (False, ["LM cevap vermedi"])
            cevap_toplam += 1
            cevap_ok += ok_cevap
            cevap_etiket = "OK" if ok_cevap else "YOK"

        print(f"{r['id']:<5}{r['tur']:<9}{arama_etiket:<16}{cevap_etiket:<8}{soru[:70]}")
        if args.llm and cevap_etiket == "YOK":
            print(f"        eksik: {eksik} | cevap: {cevap_metni[:140].replace(chr(10), ' ')}")

        sonuclar.append({
            "id": r["id"], "tur": r["tur"], "soru": soru, "beklenen_kaynak": ipucu,
            "kaynak_sirasi": sira, "ust_skor": f"{ust_skor:.3f}",
            "beklenen_ifadeler": r["beklenen_ifadeler"], "cevap_durumu": cevap_etiket,
            "eksik_ifadeler": " ; ".join(eksik), "cevap": cevap_metni,
            "ilk_kaynaklar": " || ".join(f"{n['skor']:.2f} [{n['klasor']}] {n['baslik']}" for n in notlar),
        })

    with SONUC.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(sonuclar[0].keys()))
        w.writeheader()
        w.writerows(sonuclar)

    print("\n" + "=" * 60)
    if arama_toplam:
        print(f"ARAMA: {arama_ok}/{arama_toplam} soruda beklenen kaynak ilk {args.k} notun içinde")
    if cevap_toplam:
        print(f"CEVAP: {cevap_ok}/{cevap_toplam} soruda beklenen ifadeler bulundu")
    print(f"Ayrıntı: {SONUC}")
    print("Not: Bu bir başlangıç ölçümüdür; 'YOK' çıkan satırları sonuç dosyasında kendin oku.")


if __name__ == "__main__":
    main()
