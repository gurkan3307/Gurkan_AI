"""
GURKAN AI - Bilgi Bankası üretici v7.7.2 (öncelik filtresi ve UTF-8 terminal düzeltmesi)

Üç şey bir arada:
1) PARALEL: Vikipedi'den aynı anda birkaç konu çekilir, Qwen'e aynı anda birkaç istek gider.
2) HIZLI MOD (LLM'siz): Önemli olmayan konularda not, Vikipedi metninden doğrudan
   özet + madde cümleleri çıkarılarak yazılır. Saniyeler içinde biter, kaynaklıdır.
3) HİBRİT: Senin alanlarına giren konular (ONCELIK_KELIMELER) Qwen3 8B ile yazılır.
   Qwen hata verirse o not otomatik hızlı moda düşer, script durmaz.

Çalıştırma:  python bilgi_uret_v42.py
Durdurma:    Ctrl+C (hiçbir şey bozulmaz, aynı komutla kaldığı yerden devam eder)
"""
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import date
from pathlib import Path

import requests

# Windows terminal encoding fallback: Turkish characters should not crash status output.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, OSError):
        pass

# ---------------- AYARLAR ----------------
VAULT = Path(os.environ.get("GURKAN_VAULT", r"D:\\GURKANUS27 Yapay Zeka\\GURKAN_AI_Bilgi_Bankasi"))
NOT_KLASORU = VAULT / os.environ.get("GURKAN_NOT_SUBFOLDER", "Bilgi")
KONU_DOSYASI = Path(os.environ.get("GURKAN_TOPIC_FILE", str(Path(__file__).parent / "konular.txt")))
BASARISIZ = Path(__file__).parent / "basarisiz.txt"

WIKI_DIL = "tr"
LM_URL = "http://localhost:1234/v1/chat/completions"
MODEL = os.environ.get("GURKAN_LM_MODEL", "qwen/qwen3-8b")       # LM Studio'da yüklü modelin API adıyla aynı olmalı
LLM_KULLAN = True             # False yaparsan her şey hızlı modda üretilir
MAX_KAYNAK_KARAKTER = 3500    # Qwen'e verilecek metin
MAX_TOKEN = 600               # Qwen'in yazacağı en fazla uzunluk

# Qwen düşerse (model bellekten atılır, LM Studio kapanır vb.) script hızlı nota düşmek yerine bekler.
LLM_BEKLE_SN = 30             # her denemede kaç sn beklesin
LLM_BEKLE_DENEME = 40         # en fazla kaç deneme (40 x 30 sn = 20 dk), sonra o not hızlı moda düşer
OTOMATIK_YUKLE = True         # PATH'te "lms" varsa modeli kendisi yeniden yükler
MODEL_ANAHTARI = MODEL        # lms load için model anahtarı (LM Studio'da modelin adı)

HIZLI_ISCI = 4                # aynı anda kaç Vikipedi isteği
ISTEK_ARALIGI = 0.25          # iki Vikipedi isteği arası en az bekleme (sn)
LLM_ISCI = 3                  # aynı anda kaç Qwen isteği (LM Studio Parallel >= bu olmalı)

# Bilgi kaynağı: "offline" = Vikipedi arşivi (bir kez iner, sonra hızlı ve hatasız), "api" = canlı Vikipedi
KAYNAK = os.environ.get("GURKAN_SOURCE_MODE", "api")
API_YEDEK = True              # arşivde bulunamayan konuyu (yönlendirme vb.) canlı Vikipedi'den dene
OFFLINE_KLASOR = Path(__file__).parent / "wiki_veri"
LLM_KUYRUK_MAX = 300          # Qwen sırası bu kadar dolunca yeni konu çekmeyi beklet

MAX_LINK = 15
GENISLET = True
MAKS_KONU = 40000             # toplam konu sınırı (not sayısı konudan az çıkar)
HEDEF_NOT = 26000             # klasörde bu kadar not olunca script kendiliğinden durur
ONIZLEME_MODU = True          # True: sadece öncelik listesini gösterir, hiçbir not üretmez

# Bu kelimeler başlıkta geçerse not Qwen ile yazılır; gövdedeki tesadüfi eşleşmeler tetiklemez.
ONCELIK_KELIMELER = [
    # Başlıkta geçerse Qwen'e gönderilecek teknik / AI / üretim konuları
    "yapay zeka", "makine öğrenmesi", "derin öğrenme", "sinir ağı",
    "büyük dil modeli", "dil modeli", "retrieval-augmented", "rag",
    "veri bilimi", "veri analizi", "veri tabanı", "python", "programlama",
    "yazılım geliştirme", "yazılım mühendisliği", "otomasyon", "iş akışı",
    "robotik", "algoritma", "API", "uygulama geliştirme",
    "elektronik devre", "mikrodenetleyici", "mikroişlemci", "gömülü sistem",
    "kontrol sistemi", "sinyal işleme", "güç elektroniği",
    "iş modeli", "müşteri edinme", "satış otomasyonu", "dijital pazarlama",
    "serbest çalışma", "freelance", "ürün yönetimi", "girişimcilik",
]
# -----------------------------------------

HEADERS = {"User-Agent": "GurkanAI-BilgiBankasi/0.4.3 (kisisel bilgi bankasi)"}
WIKI_SEM = threading.Semaphore(HIZLI_ISCI)
kilit = threading.Lock()
aralik_kilidi = threading.Lock()
son_istek = [0.0]
bilinen = set()       # var olan notlar, aliaslar, başarısızlar (küçük harf)
uretiliyor = set()    # şu an üretilmekte olan başlıklar


def dosya_adi(baslik: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "-", baslik).strip()


# ---------- Vikipedi ----------
def istek_bekle():
    """Tüm iş parçacıkları için ortak: Vikipedi'ye çok sık istek atmayı engeller."""
    with aralik_kilidi:
        gecen = time.time() - son_istek[0]
        if gecen < ISTEK_ARALIGI:
            time.sleep(ISTEK_ARALIGI - gecen)
        son_istek[0] = time.time()


def vikipedi_api(konu: str):
    """Canlı Vikipedi. (baslik, metin, url, linkler, hazir=False) döndürür; bulunamazsa None."""
    r = None
    for deneme in range(2):
        try:
            with WIKI_SEM:
                istek_bekle()
                r = requests.get(
                    f"https://{WIKI_DIL}.wikipedia.org/w/api.php",
                    params={
                        "action": "query", "format": "json",
                        "prop": "extracts|info|links",
                        "explaintext": 1, "exsectionformat": "plain",
                        "inprop": "url", "redirects": 1, "titles": konu,
                        "pllimit": "max", "plnamespace": 0,
                    },
                    headers=HEADERS, timeout=30,
                )
            if r.status_code in (429, 500, 502, 503, 504):
                ra = r.headers.get("Retry-After", "")
                time.sleep(int(ra) if ra.isdigit() else 3 * (deneme + 1))
                continue
            r.raise_for_status()
            break
        except requests.RequestException as exc:
            # DNS/bağlantı hatasında uzun tekrar döngüsüne girme; konu kalıcı başarısız işaretlenmez.
            if deneme == 1 or isinstance(exc, requests.ConnectionError):
                raise
            time.sleep(2)
    else:
        raise RuntimeError("Vikipedi yanıt vermedi")
    sayfa = next(iter(r.json()["query"]["pages"].values()))
    if "missing" in sayfa or not sayfa.get("extract"):
        return None
    linkler = [l["title"] for l in sayfa.get("links", [])]
    return sayfa["title"], sayfa["extract"], sayfa["fullurl"], linkler, False


# ---------- Çevrimdışı Vikipedi arşivi (Hugging Face: wikimedia/wikipedia, 20231101.tr) ----------
CEVRIMDISI = {}   # yüklenince: tablolar, ara (küçük harf başlık -> (tablo, satır)), tam (tüm başlıklar)
HF_DOSYALAR = ["20231101.tr/train-00000-of-00002.parquet", "20231101.tr/train-00001-of-00002.parquet"]


def cevrimdisi_yukle():
    import pyarrow.parquet as pq
    from huggingface_hub import hf_hub_download

    OFFLINE_KLASOR.mkdir(exist_ok=True)
    tablolar = []
    for d in HF_DOSYALAR:
        yol = hf_hub_download("wikimedia/wikipedia", d, repo_type="dataset", local_dir=str(OFFLINE_KLASOR))
        tablolar.append(pq.read_table(yol, columns=["title", "text", "url"]))
    cevrimdisi_kur(tablolar)


def cevrimdisi_kur(tablolar):
    ara, tam = {}, set()
    for ti, t in enumerate(tablolar):
        for ri, b in enumerate(t.column("title").to_pylist()):
            ara.setdefault(b.casefold(), (ti, ri))
            tam.add(b)
    CEVRIMDISI.update({"tablolar": tablolar, "ara": ara, "tam": tam})


def buyuk(s: str) -> str:
    """Türkçe kurala uygun ilk harf büyütme (i -> İ, ı -> I)."""
    if not s:
        return s
    return {"i": "İ", "ı": "I"}.get(s[0], s[0].upper()) + s[1:]


def baslik_bul(aday: str, tam: set):
    if aday in tam:
        return aday
    b = buyuk(aday)
    return b if b in tam else None


def cevrimdisi_linkler(baslik: str, metin: str) -> list:
    """Metinde geçen ve kendi başına bir Vikipedi maddesi olan ifadeleri bulur ([[bağlantı]] için).
    Türkçe ekleri (akımının -> akımı) kırparak eşleştirir."""
    tam = CEVRIMDISI["tam"]
    kel = []
    for k in metin[:10000].split():
        k = re.split(r"['’]", k.strip('.,;:()[]"“”!?…*'))[0]
        kel.append(k)
    n = len(kel)
    bulunan = {}
    kapali = set()
    for i in range(n):
        for L in (4, 3, 2, 1):
            if i + L > n:
                continue
            pencere = kel[i:i + L]
            if not all(pencere) or any(p in kapali for p in range(i, i + L)):
                continue
            son = pencere[-1]
            for kes in range(6):
                if kes and len(son) - kes < 3:
                    break
                c = baslik_bul(" ".join(pencere[:-1] + [son[:len(son) - kes]]), tam)
                if c and c != baslik and not (L == 1 and len(c) < 5) and c not in bulunan:
                    bulunan[c] = (i, L)
                    kapali.update(range(i, i + L))
                    break
    sirali = sorted(bulunan.items(), key=lambda x: x[1][0])
    cok = [c for c, (_, L) in sirali if L > 1]
    tek = [c for c, (_, L) in sirali if L == 1]
    return (cok[:10] + tek)[:MAX_LINK]


def cevrimdisi_cek(konu: str):
    kayit = CEVRIMDISI["ara"].get(konu.casefold())
    if not kayit:
        return None
    ti, ri = kayit
    t = CEVRIMDISI["tablolar"][ti]
    baslik = t.column("title")[ri].as_py()
    metin = t.column("text")[ri].as_py()
    url = t.column("url")[ri].as_py()
    if len(metin) < 50:
        return None
    return baslik, metin, url, cevrimdisi_linkler(baslik, metin), True


def vikipedi_cek(konu: str):
    """Önce arşiv, bulunamazsa (ve izin varsa) canlı Vikipedi."""
    if CEVRIMDISI:
        s = cevrimdisi_cek(konu)
        if s is not None:
            return s
        if not API_YEDEK:
            return None
    return vikipedi_api(konu)


def ilgili_konular(baslik: str, metin: str, linkler: list) -> list:
    low = metin.casefold()
    adaylar = []
    for l in linkler:
        if l.casefold() == baslik.casefold():
            continue
        if re.fullmatch(r"[\d\s.\-–]+", l) or re.match(r"^\d{1,2} \w+$", l):
            continue
        m = re.search(r"\b" + re.escape(l.casefold()) + r"\b", low)
        if m:
            adaylar.append((m.start(), l))
    adaylar.sort()
    return [l for _, l in adaylar[:MAX_LINK]]


def bolum(ilgili: list) -> str:
    if not ilgili:
        return "## İlgili Konular\n- (bağlantı bulunamadı)\n"
    return "## İlgili Konular\n" + "\n".join(f"- [[{dosya_adi(l)}]]" for l in ilgili) + "\n"


def _anahtar_metin(metin: str) -> str:
    """Türkçe başlık eşleştirmesi için aksan/şapka farklarını sadeleştirir."""
    metin = unicodedata.normalize("NFKD", metin.casefold())
    metin = "".join(ch for ch in metin if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", metin).strip()


def oncelikli(baslik: str, metin: str = "") -> bool:
    """Önceliği yalnızca başlıkta, kelime sınırlarını koruyarak belirler."""
    h = _anahtar_metin(baslik)
    for kelime in ONCELIK_KELIMELER:
        k = _anahtar_metin(kelime)
        # Kısaltmalar (RAG, API) başka kelimelerin içinde eşleşmesin:
        # ör. Ragıp -> RAG değil; hapishane -> API değil.
        desen = r"(?<!\w)" + re.escape(k) + r"(?!\w)"
        if re.search(desen, h, flags=re.UNICODE):
            return True
    return False


def llm_cikti_kontrol(govde: str) -> bool:
    """Temel biçim/boş çıktı kontrolü; gerçek doğruluk denetimi yerine geçmez."""
    if not govde or len(govde.strip()) < 100:
        return False
    metin = govde.casefold()
    if "## özet" not in metin or "## önemli noktalar" not in metin:
        return False
    maddeler = re.findall(r"(?m)^\s*[-*]\s+\S", govde)
    return len(maddeler) >= 3


# ---------- Not üretimi ----------
def cumleler(p: str) -> list:
    return [c for c in re.split(r"(?<=[.!?])\s+(?=[A-ZÇĞİÖŞÜ0-9\"“(])", p.strip()) if c]


def hizli_not(metin: str) -> str:
    """LLM'siz not: ilk paragraftan özet, sonraki paragrafların cümlelerinden maddeler."""
    paragraflar = [p.strip() for p in metin.split("\n") if len(p.strip()) >= 80]
    if not paragraflar:
        return ""
    ozet = ""
    for c in cumleler(paragraflar[0]):
        if ozet and len(ozet) + len(c) > 600:
            break
        ozet += (" " if ozet else "") + c
    if len(ozet) < 40:
        return ""
    adaylar = [cumleler(p) for p in paragraflar[1:]]
    noktalar = []
    for cs in adaylar:                       # her paragrafın ilk cümlesi
        if cs and 40 <= len(cs[0]) <= 300 and cs[0] not in noktalar:
            noktalar.append(cs[0])
        if len(noktalar) >= 8:
            break
    if len(noktalar) < 5:                    # azsa ikinci cümlelerle tamamla
        for cs in adaylar:
            if len(cs) > 1 and 40 <= len(cs[1]) <= 300 and cs[1] not in noktalar:
                noktalar.append(cs[1])
            if len(noktalar) >= 8:
                break
    govde = "## Özet\n" + ozet
    if noktalar:
        govde += "\n\n## Önemli Noktalar\n" + "\n".join("- " + n for n in noktalar)
    return govde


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
            "max_tokens": MAX_TOKEN,
        },
        timeout=300,
    )
    r.raise_for_status()
    cevap = r.json()["choices"][0]["message"]["content"]
    return re.sub(r"<think>.*?</think>", "", cevap, flags=re.DOTALL).strip()


yukle_kilidi = threading.Lock()
son_yukleme = [0.0]


def model_yukle():
    """Model düşmüşse lms ile yeniden yükler. Aynı anda tek iş parçacığı dener (2 dk arayla)."""
    with yukle_kilidi:
        if time.time() - son_yukleme[0] < 120:
            return
        son_yukleme[0] = time.time()
        if not shutil.which("lms"):
            return
        print("⚠ Qwen yüklü değil, lms ile yeniden yükleniyor...")
        try:
            subprocess.run(
                ["lms", "load", MODEL_ANAHTARI, "--identifier", MODEL, "--gpu", "max",
                 "--context-length", "4096", "--yes"],
                timeout=300, capture_output=True,
            )
        except Exception:
            pass


def model_yok_mu(e: Exception) -> bool:
    """Hata 'model yok / sunucu yok' türünden mi? (bağlam taşması gibi hatalar bekleyerek düzelmez)"""
    if isinstance(e, (requests.ConnectionError, requests.Timeout)):
        return True
    r = getattr(e, "response", None)
    if r is not None:
        t = r.text.lower()
        return r.status_code >= 500 or "no models loaded" in t or ("model" in t and "load" in t)
    return False


def qwen_dene(baslik: str, metin: str) -> str:
    """Qwen'i çağırır; model yoksa bekler ve (mümkünse) kendisi yükler."""
    for deneme in range(LLM_BEKLE_DENEME):
        try:
            return not_uret(baslik, metin)
        except requests.RequestException as e:
            if not model_yok_mu(e):
                raise
            if deneme == 0:
                print(f"⚠ Qwen yanıt vermiyor ({e.__class__.__name__}), model bekleniyor...")
            if OTOMATIK_YUKLE:
                model_yukle()
            time.sleep(LLM_BEKLE_SN)
    raise RuntimeError("Qwen uzun süre yanıt vermedi")


def kaydet(baslik, konu, govde, url, ilgili, uretim):
    yol = NOT_KLASORU / f"{dosya_adi(baslik)}.md"
    if yol.exists():
        raise FileExistsError(f"Mevcut not korunuyor, üzerine yazılmadı: {yol.name}")
    alias = ""
    if konu.casefold() != baslik.casefold():
        alias = f'aliases: ["{konu.replace(chr(34), chr(39))}"]\n'
    icerik = (
        "---\n"
        f"baslik: {baslik}\n"
        f"{alias}"
        f"kaynak: {url}\n"
        f"tarih: {date.today().isoformat()}\n"
        f"uretim: {uretim}\n"
        "---\n\n"
        f"# {baslik}\n\n"
        f"{govde}\n\n"
        f"{bolum(ilgili)}\n"
        f"**Kaynak:** [{WIKI_DIL.upper()} Vikipedi]({url})\n"
    )
    tmp = yol.with_suffix(".tmp")        # önce geçici dosyaya yaz, sonra yerine koy (yarım dosya kalmasın)
    tmp.write_text(icerik, encoding="utf-8")
    tmp.replace(yol)


def tamamla(baslik, konu):
    with kilit:
        bilinen.add(baslik.casefold())
        bilinen.add(konu.casefold())
        uretiliyor.discard(baslik.casefold())


def birak(baslik):
    with kilit:
        uretiliyor.discard(baslik.casefold())


# ---------- İşçiler ----------
HIZLI_URETIM = "otomatik (özet çıkarma, LLM'siz)"
LLM_URETIM = "otomatik (Qwen3 8B, kaynak metinden)"


def isle(konu: str) -> dict:
    """Hızlı havuzda çalışır: çeker, karar verir, hızlı notu yazar ya da Qwen'e yollar."""
    with kilit:
        if konu.casefold() in bilinen:
            return {"durum": "atla", "konu": konu}
    baslik = None
    try:
        sonuc = vikipedi_cek(konu)
        if sonuc is None:
            return {"durum": "yok", "konu": konu, "kalici": not (CEVRIMDISI and not API_YEDEK)}
        baslik, metin, url, linkler, hazir = sonuc
        bk = baslik.casefold()
        with kilit:
            if bk in bilinen or bk in uretiliyor:
                return {"durum": "atla", "konu": konu}
            uretiliyor.add(bk)
        ilgili = linkler if hazir else ilgili_konular(baslik, metin, linkler)
        if LLM_KULLAN and oncelikli(baslik, metin):
            return {"durum": "llm", "konu": konu, "baslik": baslik, "url": url,
                    "metin": metin[:30000], "ilgili": ilgili}
        govde = hizli_not(metin)
        if not govde:
            birak(baslik)
            return {"durum": "bos", "konu": konu}
        kaydet(baslik, konu, govde, url, ilgili, HIZLI_URETIM)
        tamamla(baslik, konu)
        return {"durum": "ok", "mod": "hızlı", "konu": konu, "baslik": baslik, "ilgili": ilgili}
    except Exception as e:
        if baslik:
            birak(baslik)
        return {"durum": "hata", "konu": konu, "mesaj": str(e)}


def llm_isle(d: dict) -> dict:
    """Qwen havuzunda çalışır. Qwen hata verirse hızlı nota düşer."""
    baslik, konu = d["baslik"], d["konu"]
    try:
        mod, uretim = "Qwen", LLM_URETIM
        try:
            govde = qwen_dene(baslik, d["metin"])
            if not llm_cikti_kontrol(govde):
                raise ValueError("çıktı biçim/uzunluk kontrolünü geçemedi")
        except Exception:
            govde = hizli_not(d["metin"])
            mod, uretim = "hızlı(yedek)", HIZLI_URETIM
            if not govde:
                birak(baslik)
                return {"durum": "bos", "konu": konu}
        kaydet(baslik, konu, govde, d["url"], d["ilgili"], uretim)
        tamamla(baslik, konu)
        return {"durum": "ok", "mod": mod, "konu": konu, "baslik": baslik, "ilgili": d["ilgili"]}
    except Exception as e:
        birak(baslik)
        return {"durum": "hata", "konu": konu, "mesaj": str(e)}


def bilinenler() -> set:
    s = set()
    for f in NOT_KLASORU.glob("*.md"):
        s.add(f.stem.casefold())
        bas = f.read_text(encoding="utf-8")[:800]
        m = re.search(r"^aliases: \[(.*)\]$", bas, re.M)
        if m:
            for a in re.findall(r'"([^"]+)"', m.group(1)):
                s.add(a.casefold())
    return s


def main():
    if not KONU_DOSYASI.exists():
        sys.exit(f"Konu dosyası yok: {KONU_DOSYASI}")
    NOT_KLASORU.mkdir(parents=True, exist_ok=True)

    konular = [k.strip() for k in KONU_DOSYASI.read_text(encoding="utf-8").splitlines() if k.strip()]
    # Öncelik sıralamasında da aynı güvenli kelime-sınırı kontrolünü kullan.
    # Böylece RAG, "Ragıp" içinde; API, "hapishane" içinde eşleşmez.
    oncelikli_basliklar = [k for k in konular if oncelikli(k)]
    diger_basliklar = [k for k in konular if not oncelikli(k)]
    konular = oncelikli_basliklar + diger_basliklar
    print(f"Öncelik sırası: {len(oncelikli_basliklar)} hedef başlık, {len(diger_basliklar)} diğer başlık.\n")
    if ONIZLEME_MODU:
        print("ÖNİZLEME MODU: Not üretilmeyecek ve Wikipedia arşivi yüklenmeyecek.")
        print("İlk 30 öncelikli başlık:")
        for i, baslik in enumerate(oncelikli_basliklar[:30], 1):
            print(f"{i:02d}. {baslik}")
        print("\\nKontrol tamamlandı. Üretime geçmek için ONIZLEME_MODU = False yapılmalıdır.")
        return
    gorulen = {k.casefold() for k in konular}
    if KAYNAK == "offline" and not CEVRIMDISI:
        print("Vikipedi arşivi yükleniyor (ilk seferde yaklaşık 550 MB iner, birkaç dakika sürer)...")
        try:
            cevrimdisi_yukle()
            print(f"Arşiv hazır: {len(CEVRIMDISI['ara'])} madde.\n")
        except Exception as e:
            print(f"Arşiv yüklenemedi ({e}). Canlı Vikipedi ile devam ediliyor.\n"
                  "Arşiv için: pip install pyarrow huggingface_hub\n")
    bilinen.update(bilinenler())
    if BASARISIZ.exists():
        bilinen.update(k.strip().casefold() for k in BASARISIZ.read_text(encoding="utf-8").splitlines() if k.strip())

    def kuyruga_ekle(linkler):
        if not GENISLET:
            return
        yeni = []
        for l in linkler:
            k = l.casefold()
            if k in gorulen or k in bilinen:
                continue
            if len(konular) >= MAKS_KONU:
                break
            konular.append(l)
            gorulen.add(k)
            yeni.append(l)
        if yeni:
            with open(KONU_DOSYASI, "a", encoding="utf-8") as f:
                f.write("\n" + "\n".join(yeni) + "\n")

    mevcut = len(list(NOT_KLASORU.glob("*.md")))
    sayac = {"ok": 0, "llm": 0, "hizli": 0, "yedek": 0, "atla": 0, "hata": 0, "ardisik_hata_sayaci": 0}
    bitti = 0
    t_ilk = None
    bekleyen = {}          # future -> "hizli" | "llm"
    hizli_sayi = 0
    llm_sayi = 0
    sira = 0

    def eta():
        if t_ilk is None or sayac["ok"] < 5:
            return ""
        gecen = max(time.time() - t_ilk, 1)
        hiz = sayac["ok"] / gecen                      # not/sn
        kalan = max(len(konular) - bitti, 0)
        dk = int(kalan / hiz / 60)
        return (f" | {hiz * 60:.0f} not/dk | Qwen kuyruğu {llm_sayi} | "
                f"kalan ~{kalan} konu ≈ {dk // 60} sa {dk % 60} dk")

    hizli_havuz = ThreadPoolExecutor(HIZLI_ISCI)
    llm_havuz = ThreadPoolExecutor(LLM_ISCI)
    print(f"{len(konular)} konu var. Hızlı işçi: {HIZLI_ISCI}, Qwen işçi: {LLM_ISCI}\n")

    try:
        while True:
            while sira < len(konular) and hizli_sayi < HIZLI_ISCI * 3 and llm_sayi < LLM_KUYRUK_MAX \
                    and mevcut + sayac["ok"] +  hizli_sayi + llm_sayi < HEDEF_NOT:
                f = hizli_havuz.submit(isle, konular[sira])
                bekleyen[f] = "hizli"
                hizli_sayi += 1
                sira += 1
            if not bekleyen:
                break
            if sayac.get("ardisik_hata_sayaci", 0) >= 25:
                break
            biten, _ = wait(list(bekleyen), return_when=FIRST_COMPLETED)
            for f in biten:
                tur = bekleyen.pop(f)
                if tur == "hizli":
                    hizli_sayi -= 1
                else:
                    llm_sayi -= 1
                try:
                    d = f.result()
                except Exception as e:
                    d = {"durum": "hata", "konu": "?", "mesaj": str(e)}

                # Ardışık hata sayacı: hata olduğunda artsın, ok/atla/yok/LLM olduğunda sıfırlanır
                if d["durum"] == "hata":
                    sayac["ardisik_hata_sayaci"] += 1
                else:
                    sayac["ardisik_hata_sayaci"] = 0

                if d["durum"] == "llm":                    # Qwen kuyruğuna al, sayma
                    bekleyen[llm_havuz.submit(llm_isle, d)] = "llm"
                    llm_sayi += 1
                    continue

                bitti += 1
                etiket = f"[{bitti}/{len(konular)}]"
                if d["durum"] == "atla":
                    sayac["atla"] += 1
                    if sayac["atla"] % 100 == 0:
                        print(f"{etiket} ... {sayac['atla']} konu atlandı (zaten var)")
                elif d["durum"] == "yok":
                    sayac["hata"] += 1
                    if d.get("kalici", True):
                        with open(BASARISIZ, "a", encoding="utf-8") as bf:
                            bf.write(d["konu"] + "\n")
                        bilinen.add(d["konu"].casefold())
                    print(f"{etiket} Vikipedi'de yok: {d['konu']}")
                elif d["durum"] == "ok":
                    if t_ilk is None:
                        t_ilk = time.time()
                    sayac["ok"] += 1
                    sayac["llm" if d["mod"] == "Qwen" else ("yedek" if "yedek" in d["mod"] else "hizli")] += 1
                    kuyruga_ekle(d["ilgili"])
                    print(f"{etiket} OK [{d['mod']}]: {d['baslik']} ({len(d['ilgili'])} link){eta()}")
                else:                                       # bos / hata
                    sayac["hata"] += 1
                    print(f"{etiket} {d['durum'].upper()} ({d['konu']}): {d.get('mesaj', 'metin yetersiz')}")

                # 25 adet consecutive hata algılandı - dur
                if sayac.get("ardisik_hata_sayaci", 0) >= 25:
                    print(f"\n⚠ 25 adet consecutive hata algılandı! Son hata mesajı: {d.get('mesaj', 'bilinmiyor')}")
                    print("Yeni iş göndermeyi bırak, havadaki işleri bekliyor...")
                    break
    except KeyboardInterrupt:
        print("\nDurduruluyor... (yapılmış notlar güvende, aynı komutla devam edersin)")
        os._exit(0)

    hizli_havuz.shutdown()
    llm_havuz.shutdown()
    toplam = len(list(NOT_KLASORU.glob("*.md")))
    print(f"\nBitti. Klasördeki toplam not: {toplam}" + (" (hedefe ulaşıldı)" if toplam >= HEDEF_NOT else ""))
    print(f"Yeni: {sayac['ok']} (Qwen {sayac['llm']}, hızlı {sayac['hizli']}, "
          f"yedek {sayac['yedek']}) | Atlanan: {sayac['atla']} | Hatalı/yok: {sayac['hata']}")


if __name__ == "__main__":
    # UI tarafından çağrıldığında paket sınırı ve klasörler ortam değişkenlerinden gelir.
    try:
        paket = max(1, int(sys.argv[1])) if len(sys.argv) > 1 else 10
    except Exception:
        paket = 10
    NOT_KLASORU.mkdir(parents=True, exist_ok=True)
    mevcut = len(list(NOT_KLASORU.glob("*.md")))
    HEDEF_NOT = mevcut + paket
    ONIZLEME_MODU = False
    main()
