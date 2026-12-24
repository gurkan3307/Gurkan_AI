"""
GURKAN AI - Bilgi Bankası üretici v2 (wiki bağlantılı)

Yenilikler:
- Her nota "İlgili Konular" bölümü eklenir: [[wikilink]] ile diğer notlara bağlanır
  (bağlantılar Vikipedi'nin gerçek iç linklerinden gelir, model uydurmaz)
- Eski notlara da (LLM kullanmadan, hızlıca) bağlantı bölümü eklenir
- Bulunan yeni konular konular.txt'ye otomatik eklenir (kar topu etkisi), MAKS_KONU'ya kadar
- Yönlendirmeli başlıklar (örn. "Yapay zeka" -> "Yapay zekâ") aliases ile çözülür

Çalıştırma:  python bilgi_uret_v2.py
"""
import re
import sys
import time
from datetime import date
from pathlib import Path

import requests

# ---------------- AYARLAR ----------------
VAULT = Path(r"D:\GURKANUS27 Yapay Zeka\GURKAN_AI_Bilgi_Bankasi")
NOT_KLASORU = VAULT / "Bilgi"
KONU_DOSYASI = Path(__file__).parent / "konular.txt"

WIKI_DIL = "tr"
LM_URL = "http://localhost:1234/v1/chat/completions"
MODEL = "qwen/qwen3-8b"                # LM Studio'daki model adıyla aynı yap
MAX_KAYNAK_KARAKTER = 600
BEKLEME = 0.3

MAX_LINK = 15                     # her nota en fazla kaç [[bağlantı]]
GENISLET = True                   # bulunan yeni konuları listeye ekle
MAKS_KONU = 3000                  # toplam konu sınırı
# -----------------------------------------

HEADERS = {"User-Agent": "GurkanAI-BilgiBankasi/0.2 (kisisel egitim projesi)"}


def dosya_adi(baslik: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "-", baslik).strip()


def vikipedi_cek(konu: str):
    """(baslik, metin, url, linkler) döndürür; bulunamazsa None."""
    r = requests.get(
        f"https://{WIKI_DIL}.wikipedia.org/w/api.php",
        params={
            "action": "query",
            "format": "json",
            "prop": "extracts|info|links",
            "explaintext": 1,
            "exsectionformat": "plain",
            "inprop": "url",
            "redirects": 1,
            "titles": konu,
            "pllimit": "max",
            "plnamespace": 0,
        },
        headers=HEADERS,
        timeout=30,
    )
    r.raise_for_status()
    sayfa = next(iter(r.json()["query"]["pages"].values()))
    if "missing" in sayfa or not sayfa.get("extract"):
        return None
    linkler = [l["title"] for l in sayfa.get("links", [])]
    return sayfa["title"], sayfa["extract"], sayfa["fullurl"], linkler


def ilgili_konular(baslik: str, metin: str, linkler: list) -> list:
    """Sadece metinde geçen linkleri seç, metinde ilk geçiş sırasına göre sırala."""
    low = metin.casefold()
    adaylar = []
    for l in linkler:
        if l.casefold() == baslik.casefold():
            continue
        if re.fullmatch(r"[\d\s.\-–]+", l) or re.match(r"^\d{1,2} \w+$", l):
            continue  # yıl / tarih
        m = re.search(r"\b" + re.escape(l.casefold()) + r"\b", low)
        if m:
            adaylar.append((m.start(), l))
    adaylar.sort()
    return [l for _, l in adaylar[:MAX_LINK]]


def bolum(ilgili: list) -> str:
    if not ilgili:
        return "## İlgili Konular\n- (bağlantı bulunamadı)\n"
    return "## İlgili Konular\n" + "\n".join(f"- [[{dosya_adi(l)}]]" for l in ilgili) + "\n"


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
            "max_tokens": 600,
        },
        timeout=300,
    )
    r.raise_for_status()
    cevap = r.json()["choices"][0]["message"]["content"]
    return re.sub(r"<think>.*?</think>", "", cevap, flags=re.DOTALL).strip()


def kaydet(baslik: str, konu: str, govde: str, url: str, ilgili: list):
    yol = NOT_KLASORU / f"{dosya_adi(baslik)}.md"
    alias = ""
    if konu.casefold() != baslik.casefold():
        alias = f'aliases: ["{konu.replace(chr(34), chr(39))}"]\n'
    icerik = (
        "---\n"
        f"baslik: {baslik}\n"
        f"{alias}"
        f"kaynak: {url}\n"
        f"tarih: {date.today().isoformat()}\n"
        "uretim: otomatik (Qwen3 8B, kaynak metinden)\n"
        "---\n\n"
        f"# {baslik}\n\n"
        f"{govde}\n\n"
        f"{bolum(ilgili)}\n"
        f"**Kaynak:** [{WIKI_DIL.upper()} Vikipedi]({url})\n"
    )
    yol.write_text(icerik, encoding="utf-8")


def bilinenler() -> set:
    """Var olan notların dosya adları + aliases (küçük harf)."""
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
    gorulen = {k.casefold() for k in konular}
    bilinen = bilinenler()
    basarisiz = KONU_DOSYASI.parent / "basarisiz.txt"
    if basarisiz.exists():
        bilinen |= {k.strip().casefold() for k in basarisiz.read_text(encoding="utf-8").splitlines() if k.strip()}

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

    basarili = guncellenen = atlanan = hatali = 0
    i = 0
    aktif_say = 0
    aktif_sure = 0.0

    def eta(sira):
        """Ortalama üretim hızına göre kalan süre tahmini."""
        if aktif_say < 3:
            return ""
        sn = aktif_sure / aktif_say
        kalan = max(len(konular) - sira, 0)
        dk = int(kalan * sn / 60)
        return f" | {sn:.0f} sn/not | kalan ~{kalan} konu ≈ {dk // 60} sa {dk % 60} dk"
    while i < len(konular):
        konu = konular[i]
        i += 1
        t_i = time.time()
        etiket = f"[{i}/{len(konular)}]"
        yol = NOT_KLASORU / f"{dosya_adi(konu)}.md"
        try:
            if yol.exists():
                txt = yol.read_text(encoding="utf-8")
                if "## İlgili Konular" in txt:
                    atlanan += 1
                    print(f"{etiket} atla (var): {konu}")
                    continue
                # eski not: LLM'siz sadece bağlantı bölümü ekle
                sonuc = vikipedi_cek(konu)
                if sonuc is None:
                    hatali += 1
                    print(f"{etiket} Vikipedi'de yok: {konu}")
                    continue
                baslik, metin, url, linkler = sonuc
                ilgili = ilgili_konular(baslik, metin, linkler)
                k = txt.rfind("**Kaynak:**")
                if k >= 0:
                    txt = txt[:k] + bolum(ilgili) + "\n" + txt[k:]
                else:
                    txt = txt + "\n" + bolum(ilgili)
                yol.write_text(txt, encoding="utf-8")
                kuyruga_ekle(ilgili)
                guncellenen += 1
                print(f"{etiket} bağlantı eklendi: {konu} ({len(ilgili)} link)")
            elif konu.casefold() in bilinen:
                atlanan += 1
                print(f"{etiket} atla (alias): {konu}")
                continue
            else:
                sonuc = vikipedi_cek(konu)
                if sonuc is None:
                    hatali += 1
                    print(f"{etiket} Vikipedi'de yok: {konu}")
                    with open(basarisiz, "a", encoding="utf-8") as f:
                        f.write(konu + "\n")
                    bilinen.add(konu.casefold())
                    continue
                baslik, metin, url, linkler = sonuc
                govde = not_uret(baslik, metin)
                if len(govde) < 50:
                    hatali += 1
                    print(f"{etiket} boş çıktı: {konu}")
                    continue
                ilgili = ilgili_konular(baslik, metin, linkler)
                kaydet(baslik, konu, govde, url, ilgili)
                bilinen.add(baslik.casefold())
                bilinen.add(konu.casefold())
                kuyruga_ekle(ilgili)
                basarili += 1
                print(f"{etiket} OK: {baslik} ({len(ilgili)} link){eta(i)}")
        except Exception as e:
            hatali += 1
            print(f"{etiket} HATA ({konu}): {e}")
        time.sleep(BEKLEME)
        aktif_sure += time.time() - t_i
        aktif_say += 1

    print(f"\nBitti. Yeni: {basarili} | Bağlantı eklenen: {guncellenen} | Atlanan: {atlanan} | Hatalı: {hatali}")


if __name__ == "__main__":
    main()
