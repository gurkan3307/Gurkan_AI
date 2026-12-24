"""
GURKAN AI - Resmi Gazete takibi (v2.9.8, 1. parca)

Resmi Gazete'nin gunluk sayfalarini tarar, elektrik/enerji ile ilgili maddeleri
bulur ve her biri icin TASLAK not uretir. Taslaklar vault'a degil, bu dosyanin
yanindaki rg_taslaklar/ klasorune yazilir. Bilgi Cekirdegi'ne (indekse) GIRMEZ.
Hicbir mevcut dosyayi degistirmez ya da silmez.

Kullanim:
  python rg_takip.py --tarih 2026-10-19 --sadece-liste   # sadece maddeleri listele, hicbir sey yazma
  python rg_takip.py --tarih 2026-10-19                  # eslesenler icin taslak yaz
  python rg_takip.py --bas 2026-10-01 --bit 2026-10-31   # tarih araligi
  python rg_takip.py --son 7                             # son 7 gun (varsayilan)

Taslaklar ham metindir; dogrulanmamistir. Cekirdege girmeden once Gurkan birincil
kaynakla karsilastirip kendi cumleleriyle ozetler.
"""
import argparse
import csv
import json
import re
import time
import unicodedata
from datetime import date, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen

BASE = Path(__file__).resolve().parent
TASLAK_DIR = BASE / "rg_taslaklar"
CACHE_DIR = BASE / "rg_cache"
LOG_CSV = BASE / "rg_takip_log.csv"

# Baslikta gecerse madde "eslesen" sayilir (Turkce kucuk harfe cevrilmis halde ara)
ANAHTAR = [
    "elektrik", "enerji", "epdk", "lisanssız", "yenilenebilir",
    "şarj hizmet", "topraklama", "fen adamları",
    "dağıtım tarife", "doğal gaz",
]
UA = {"User-Agent": "Mozilla/5.0 (GurkanAI RG takip; kisisel arastirma)"}
BEKLE = 1.0          # istekler arasi saniye
HAM_METIN_MAX = 30000


# ---------------------------------------------------------------- yardimcilar
def coz(veri: bytes) -> str:
    """Resmi Gazete sayfalari cogunlukla cp1254; once utf-8 dene."""
    try:
        return veri.decode("utf-8")
    except UnicodeDecodeError:
        return veri.decode("cp1254", errors="replace")


def tr_kucuk(s: str) -> str:
    return s.replace("İ", "i").replace("I", "ı").lower()


def eslesen(baslik: str) -> list:
    k = tr_kucuk(baslik)
    return [a for a in ANAHTAR if a in k]


def slug(s: str) -> str:
    s = s.replace("ı", "i").replace("İ", "I")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")
    return s[:70] or "madde"


class _Linkler(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.linkler = []
        self._href = None
        self._buf = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._buf = []

    def handle_data(self, data):
        if self._href is not None:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.linkler.append((self._href, " ".join("".join(self._buf).split())))
            self._href = None


class _Metin(HTMLParser):
    SKIP = {"script", "style"}
    SATIR = {"p", "br", "tr", "div", "li", "h1", "h2", "h3", "table"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parcalar = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        elif tag in self.SATIR:
            self.parcalar.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.parcalar.append(data)


def metin_cikar(html: str) -> str:
    p = _Metin()
    p.feed(html)
    satirlar = [" ".join(s.split()) for s in "".join(p.parcalar).split("\n")]
    cikti = []
    for s in satirlar:
        if s or (cikti and cikti[-1]):
            cikti.append(s)
    return "\n".join(cikti).strip()


def getir(url: str, deneme: int = 3):
    """Sayfayi indirir; gecici hatada 3 kez dener. 404'te None doner."""
    son = None
    for i in range(deneme):
        try:
            with urlopen(Request(url, headers=UA), timeout=25) as r:
                return coz(r.read())
        except HTTPError as e:
            if e.code == 404:
                return None
            son = e
        except (URLError, TimeoutError, OSError) as e:
            son = e
        time.sleep(2 * (i + 1))
    raise son


def gun_url(d: date) -> str:
    return f"https://www.resmigazete.gov.tr/eskiler/{d:%Y}/{d:%m}/{d:%Y%m%d}.htm"


def ogeler(html: str, url: str, d: date) -> list:
    """Gunluk sayfadaki madde baglantilari: [(baslik, tam_url)]"""
    p = _Linkler()
    p.feed(html)
    ds = f"{d:%Y%m%d}"
    sonuc, goruldu = [], set()
    for href, text in p.linkler:
        if not href or len(text) < 12:
            continue
        h = href.lower()
        if not (h.endswith(".htm") or h.endswith(".html")) or ds not in h:
            continue
        tam = urljoin(url, href)
        if tam in goruldu or tam == url:
            continue
        goruldu.add(tam)
        temiz = re.sub(r"^[^\w]+", "", text)   # baştaki "--", "–" gibi işaretleri at
        sonuc.append((temiz or text, tam))
    return sonuc


def rg_sayi(html: str) -> str:
    m = re.search(r"(\d{5})\s+Say", metin_cikar(html)) or re.search(r"(\d{5})\s+Say", html)
    return m.group(1) if m else ""


def taslak_yaz(d: date, sayi: str, baslik: str, url: str, anahtarlar: list, ham: str) -> Path:
    TASLAK_DIR.mkdir(exist_ok=True)
    yol = TASLAK_DIR / f"{d:%Y-%m-%d}_{slug(baslik)}.md"
    if yol.exists():
        return yol  # mevcut taslagi ezme
    kesik = ham[:HAM_METIN_MAX]
    ek = "\n\n[Metin " + str(HAM_METIN_MAX) + " karakterde kesildi.]" if len(ham) > HAM_METIN_MAX else ""
    icerik = (
        "---\n"
        f"title: {json.dumps(baslik, ensure_ascii=False)}\n"
        "durum: taslak_otomatik_ham_metin\n"
        "kaynak_turu: mevzuat\n"
        f"kaynak_url: {json.dumps(url)}\n"
        f"birincil_kaynak: \"Resmî Gazete, {d:%d/%m/%Y}, sayı {sayi or 'bilinmiyor'}\"\n"
        f"yayim_tarihi: {d:%Y-%m-%d}\n"
        f"cekim_tarihi: {date.today():%Y-%m-%d}\n"
        "degisim_riski: yuksek\n"
        "lisans: \"resmî metin; özet kendi ifademizle yazılacak\"\n"
        f"eslesen_anahtarlar: {json.dumps(anahtarlar, ensure_ascii=False)}\n"
        "---\n\n"
        f"# {baslik}\n\n"
        "> OTOMATİK TASLAK. Aşağıdaki metin Resmî Gazete'den ham olarak çekildi; doğrulanmadı ve "
        "özetlenmedi. Bilgi Çekirdeği'ne girmeden önce Gurkan birincil kaynakla karşılaştırıp kendi "
        "ifadesiyle özetleyecek. Onaylı notta ham metin bırakılmaz.\n\n"
        "## Ham metin\n\n"
        f"{kesik}{ek}\n"
    )
    yol.write_text(icerik, encoding="utf-8")
    return yol


def log_yaz(satirlar: list):
    yeni = not LOG_CSV.exists()
    with LOG_CSV.open("a", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        if yeni:
            w.writerow(["tarih", "rg_sayi", "baslik", "url", "anahtarlar", "taslak_dosya"])
        w.writerows(satirlar)


# ------------------------------------------------------------------- ana akis
def gunleri_sec(args) -> list:
    if args.tarih:
        return [datetime.strptime(args.tarih, "%Y-%m-%d").date()]
    if args.bas:
        bas = datetime.strptime(args.bas, "%Y-%m-%d").date()
        bit = datetime.strptime(args.bit, "%Y-%m-%d").date() if args.bit else date.today()
        return [bas + timedelta(days=i) for i in range((bit - bas).days + 1)]
    bugun = date.today()
    return [bugun - timedelta(days=i) for i in range(args.son - 1, -1, -1)]


def main():
    ap = argparse.ArgumentParser(description="Resmi Gazete elektrik/enerji takibi")
    ap.add_argument("--tarih", help="tek gun, YYYY-AA-GG")
    ap.add_argument("--bas", help="aralik baslangici, YYYY-AA-GG")
    ap.add_argument("--bit", help="aralik sonu (bos = bugun)")
    ap.add_argument("--son", type=int, default=7, help="son N gun (varsayilan 7)")
    ap.add_argument("--sadece-liste", action="store_true", help="hicbir dosya yazma, maddeleri listele")
    args = ap.parse_args()

    toplam_madde = toplam_eslesen = 0
    log = []
    kontrol_et = []   # 0 madde ya da baglanti hatasi olan gunler
    for d in gunleri_sec(args):
        url = gun_url(d)
        try:
            html = getir(url)
        except (URLError, TimeoutError, OSError) as e:
            print(f"\n{d:%d.%m.%Y}: baglanti hatasi, 3 deneme basarisiz ({type(e).__name__}: {e})")
            kontrol_et.append(f"{d:%d.%m.%Y} (baglanti hatasi)")
            continue
        time.sleep(BEKLE)
        if html is None:
            print(f"\n{d:%d.%m.%Y}: sayfa yok (404)")
            continue
        if not args.sadece_liste:
            CACHE_DIR.mkdir(exist_ok=True)
            (CACHE_DIR / f"{d:%Y%m%d}.html").write_text(html, encoding="utf-8")

        sayi = rg_sayi(html)
        liste = ogeler(html, url, d)
        print(f"\n=== {d:%d.%m.%Y} | RG sayı: {sayi or '?'} | {len(liste)} madde ===")
        if not liste:
            print("  Madde bağlantısı bulunamadı; sayfa yapısı beklenenden farklı olabilir.")
            print("  --sadece-liste kullanmadan çalıştır, rg_cache klasöründeki dosyayı bana gönder.")
            kontrol_et.append(f"{d:%d.%m.%Y} (0 madde)")
            if args.sadece_liste:
                CACHE_DIR.mkdir(exist_ok=True)
                (CACHE_DIR / f"{d:%Y%m%d}.html").write_text(html, encoding="utf-8")
            continue

        for i, (baslik, link) in enumerate(liste, 1):
            toplam_madde += 1
            ks = eslesen(baslik)
            print(f" {'*' if ks else ' '} {i:02d}. {baslik[:110]}")
            if not ks:
                continue
            toplam_eslesen += 1
            if args.sadece_liste:
                continue
            try:
                madde_html = getir(link)
                time.sleep(BEKLE)
            except (URLError, TimeoutError, OSError) as e:
                print(f"      madde indirilemedi: {type(e).__name__}")
                continue
            if madde_html is None:
                print("      madde sayfası yok (404)")
                continue
            yol = taslak_yaz(d, sayi, baslik, link, ks, metin_cikar(madde_html))
            print(f"      -> taslak: {yol.name}")
            log.append([f"{d:%Y-%m-%d}", sayi, baslik, link, ",".join(ks), yol.name])

    if log:
        log_yaz(log)
    if kontrol_et:
        print("\nKONTROL ET (kaçan madde olabilir): " + ", ".join(kontrol_et))
    print(f"\nToplam {toplam_madde} madde tarandı, {toplam_eslesen} tanesi elektrik/enerji ile eşleşti (*).")
    if args.sadece_liste:
        print("Sadece liste modu: hiçbir dosya yazılmadı.")
    else:
        print(f"Taslaklar: {TASLAK_DIR}")


if __name__ == "__main__":
    main()
