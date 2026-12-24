"""v7.7.1 entegrasyon testi: GERCEK gurkan_ai_bilgi_uret_v7_7_0.py kodunu test eder.
Gercek bilgi bankasina ve basarisiz.txt'ye YAZMAZ: tum yollar gecici klasore yonlendirilir.
Wikipedia / LM Studio kullanilmaz: isle() sahte fonksiyonla degistirilir."""
import contextlib
import io
import os
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="v771_test_"))

# Import'tan ONCE ortam degiskenleri gecici klasore ayarlanir
os.environ["GURKAN_VAULT"] = str(TMP / "vault")
os.environ["GURKAN_NOT_SUBFOLDER"] = "Bilgi"
os.environ["GURKAN_TOPIC_FILE"] = str(TMP / "konular.txt")
os.environ["GURKAN_SOURCE_MODE"] = "api"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import importlib
mod = importlib.import_module(os.environ.get("MOTOR", "gurkan_ai_bilgi_uret_v7_7_0"))
# Test duzeltmesi: NOT_KLASORU'nun orijinal degerini kaydet (ortam degiskenlerinden)
_original_not_klasoru = getattr(mod, "NOT_KLASORU", None)


def altinda(yol):
    try:
        Path(yol).resolve().relative_to(TMP.resolve())
        return True
    except ValueError:
        return False


def yollari_kontrol():
    for ad in ("NOT_KLASORU", "KONU_DOSYASI", "BASARISIZ"):
        if not altinda(getattr(mod, ad)):
            print("GUVENLIK: " + ad + " gecici klasorde degil, test durduruldu.")
            sys.exit(2)


class SahteIsle:
    def __init__(self, davranis=None):
        self.davranis = davranis or {}
        self.cagrilar = []
        self.kilit = threading.Lock()

    def __call__(self, konu):
        with self.kilit:
            self.cagrilar.append(konu)
        time.sleep(0.01)
        d = self.davranis.get(konu, "ok")
        if d == "istisna":
            raise RuntimeError("sahte hata")
        if d == "yok":
            return {"durum": "yok", "konu": konu, "kalici": True}
        return {"durum": "ok", "konu": konu, "mod": "hizli", "baslik": konu, "ilgili": []}


def yeni_kosu():
    kos = Path(tempfile.mkdtemp(dir=TMP))
    notlar = kos / "Bilgi"
    notlar.mkdir()
    return kos, notlar


def main_calistir(konular, paket, davranis=None):
    kos, notlar = yeni_kosu()
    konu_dosyasi = kos / "konular.txt"
    konu_dosyasi.write_text("\n".join(konular) + "\n", encoding="utf-8")
    # NOT_KLASORU'yi gecici klasore ayarla
    mod.NOT_KLASORU = notlar
    mod.KONU_DOSYASI = konu_dosyasi
    mod.BASARISIZ = kos / "basarisiz.txt"
    mod.GENISLET = False
    mod.ONIZLEME_MODU = False
    mod.bilinen.clear()
    mod.uretiliyor.clear()
    yollari_kontrol()
    mod.HEDEF_NOT = len(list(notlar.glob("*.md"))) + paket
    sahte = SahteIsle(davranis)
    gercek = mod.isle
    mod.isle = sahte
    cikti = io.StringIO()
    try:
        with contextlib.redirect_stdout(cikti):
            mod.main()
    finally:
        mod.isle = gercek
    return sahte, cikti.getvalue(), kos


def test_bilinenler():
    kos, notlar = yeni_kosu()
    (notlar / "Elektrik.md").write_text(
        '---\naliases: ["Voltaj", "Guc"]\n---\nicerik\n', encoding="utf-8")
    (notlar / "Direnc.md").write_text("icerik\n", encoding="utf-8")
    # NOT_KLASORU'yi gecici klasore ayarla; test bittikten sonra geri yukle
    onceki_not_klasoru = getattr(mod, "NOT_KLASORU", None)
    mod.NOT_KLASORU = notlar
    yollari_kontrol_notlar_only()
    s = mod.bilinenler()
    beklenen = {"elektrik", "voltaj", "guc", "direnc"}
    print("  bilinenler(): " + str(sorted(s)))
    assert s == beklenen, "Beklenen " + str(sorted(beklenen)) + ", elde edilen " + str(sorted(s))
    # NOT_KLASORU'yi onceki degerine geri yukle (kok duzeltme)
    if onceki_not_klasoru is not None:
        mod.NOT_KLASORU = onceki_not_klasoru
    elif hasattr(mod, "NOT_KLASORU"):
        del mod.NOT_KLASORU


def yollari_kontrol_notlar_only():
    if not altinda(mod.NOT_KLASORU):
        print("GUVENLIK: NOT_KLASORU gecici klasorde degil, test durduruldu.")
        sys.exit(2)


def test_paket_siniri():
    konular = ["Konu %d" % i for i in range(1, 26)]
    sahte, cikti, kos = main_calistir(konular, 10)
    islenen = len(sahte.cagrilar)
    print("  Paket: 10, islenen konu: %d" % islenen)
    assert islenen == 10, "Paket 10 iken %d konu islendi" % islenen


def test_hata_yonetimi():
    konular = ["Iyi 1", "Patlayan", "Yok Konu", "Iyi 2"]
    davranis = {"Patlayan": "istisna", "Yok Konu": "yok"}
    sahte, cikti, kos = main_calistir(konular, 10, davranis)
    print("  islenen: %d" % len(sahte.cagrilar))
    assert len(sahte.cagrilar) == 4, "4 konu islenmeliydi, %d islendi" % len(sahte.cagrilar)
    bas = (kos / "basarisiz.txt").read_text(encoding="utf-8")
    assert "Yok Konu" in bas, "Kalici 'yok' konu basarisiz.txt'ye yazilmadi"
    assert "Patlayan" not in bas, "Istisna veren konu kalici basarisizlara yazilmamaliydi"
    assert "Yeni: 2 " in cikti, "Ozet satirinda 'Yeni: 2' bekleniyordu"


def calistir():
    testler = [
        ("bilinenler_gercek", test_bilinenler),
        ("paket_siniri_gercek_main", test_paket_siniri),
        ("hata_yonetimi_gercek_main", test_hata_yonetimi),
    ]
    sonuclar = []
    for ad, fn in testler:
        print("\n=== " + ad + " ===")
        try:
            fn()
            sonuclar.append((ad, "PASS", ""))
        except AssertionError as e:
            sonuclar.append((ad, "FAIL", str(e)))
        except Exception as e:
            sonuclar.append((ad, "HATA", type(e).__name__ + ": " + str(e)))
    print("\n" + "=" * 60)
    print("v7.7.1 GERCEK MOTOR TEST RAPORU")
    print("=" * 60)
    for ad, durum, mesaj in sonuclar:
        print(ad + ": " + durum + ("  -> " + mesaj if mesaj else ""))
    tamam = all(d == "PASS" for _, d, _ in sonuclar)
    print("=" * 60)
    print("SONUC: " + ("HEPSI GECTI" if tamam else "BASARISIZ TEST VAR"))
    return tamam


if __name__ == "__main__":
    ok = calistir()
    shutil.rmtree(TMP, ignore_errors=True)
    sys.exit(0 if ok else 1)