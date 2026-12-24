# GURKAN AI v4.4 - Güvenli konu denetimi ve 5-not test hazırlığı
# Bu dosya bilgi_uret_v43.py dosyasını DEĞİŞTİRMEZ ve otomatik olarak çalıştırmaz.
# Varsayılan mod salt okunur önizlemedir; üretim yapmaz.

from pathlib import Path
import re
import unicodedata
import json
import sys

ROOT = Path(__file__).resolve().parent
TOPICS_FILE = ROOT / "konular.txt"
REPORT_FILE = ROOT / "GURKAN_AI_konu_raporu_v44.txt"
CANDIDATE_FILE = ROOT / "GURKAN_AI_5_test_konusu.json"

# GURKAN AI hedeflerine yönelik konu kümeleri. Kelime/ifade sınırlarıyla eşleşir.
GROUPS = {
    "AI ve yerel modeller": [
        "yapay zeka", "makine öğrenmesi", "derin öğrenme", "sinir ağı",
        "büyük dil modeli", "dil modeli", "llm", "transformer", "retrieval augmented generation",
        "vektör veritabanı", "embedding", "lm studio", "model nicemleme"
    ],
    "Python ve yazılım": [
        "python", "programlama", "yazılım geliştirme", "yazılım mühendisliği",
        "github", "api", "json", "veri yapısı", "algoritma", "hata ayıklama",
        "test otomasyonu", "komut satırı"
    ],
    "Otomasyon ve veri": [
        "otomasyon", "iş akışı", "web scraping", "web kazıma", "excel", "csv",
        "veri analizi", "veri bilimi", "veri tabanı", "raporlama", "selenium", "playwright"
    ],
    "Ürün ve gelir": [
        "iş modeli", "müşteri edinme", "satış otomasyonu", "dijital pazarlama",
        "serbest çalışma", "freelance", "girişimcilik", "ürün yönetimi",
        "müşteri ilişkileri yönetimi", "lead generation", "potansiyel müşteri",
        "fiyatlandırma", "teklif hazırlama"
    ],
    "Bilgi bankası ve arama": [
        "bilgi yönetimi", "bilgi grafiği", "bilgi bankası", "semantik arama",
        "anlamsal arama", "arama motoru", "bilgi erişimi", "obsidian", "chunking", "vektör arama"
    ],
}

# Yalnızca aksan/diakritik farklarını inceleyen anahtar. Türkçe i/ı farkını KORUR.
def normalize_accent_only(value: str) -> str:
    value = value.casefold()
    value = unicodedata.normalize("NFD", value)
    value = "".join(ch for ch in value if unicodedata.category(ch) != "Mn")
    value = re.sub(r"[^\w]+", " ", value, flags=re.UNICODE)
    return re.sub(r"\s+", " ", value).strip()

def normalize_strict(value: str) -> str:
    value = value.casefold()
    value = re.sub(r"[^\w]+", " ", value, flags=re.UNICODE)
    return re.sub(r"\s+", " ", value).strip()

def has_phrase(title: str, phrase: str) -> bool:
    # Normalize both sides identically; exact phrase boundaries avoid substring hits like API in "hapishane".
    t, p = normalize_strict(title), normalize_strict(phrase)
    return bool(p and re.search(r"(?<!\w)" + re.escape(p) + r"(?!\w)", t))

def read_titles(path: Path):
    raw = path.read_text(encoding="utf-8-sig")
    return [line.strip() for line in raw.splitlines() if line.strip()]

def main():
    if not TOPICS_FILE.exists():
        print("HATA: konular.txt bu betikle aynı klasörde bulunamadı.")
        print("Bu dosyayı mevcut GURKAN_AI klasörüne, konular.txt ile yan yana koy.")
        input("Çıkmak için Enter...")
        return

    titles = read_titles(TOPICS_FILE)
    strict_groups = {}
    accent_groups = {}
    for title in titles:
        strict_groups.setdefault(normalize_strict(title), []).append(title)
        accent_groups.setdefault(normalize_accent_only(title), []).append(title)

    exact_norm_dupes = [v for v in strict_groups.values() if len(v) > 1]
    accent_dupes = [v for v in accent_groups.values() if len(set(v)) > 1]

    candidates = []
    for title in titles:
        matched = [group for group, phrases in GROUPS.items()
                   if any(has_phrase(title, phrase) for phrase in phrases)]
        if matched:
            candidates.append({"title": title, "groups": matched})

    # Keep the candidate list focused; prefer titles matching AI / automation / information systems,
    # but don't assert that a keyword match means quality or correctness.
    priority_order = {
        "AI ve yerel modeller": 0,
        "Otomasyon ve veri": 1,
        "Bilgi bankası ve arama": 2,
        "Python ve yazılım": 3,
        "Ürün ve gelir": 4,
    }
    candidates.sort(key=lambda item: (
        min(priority_order[g] for g in item["groups"]),
        -len(item["groups"]),
        normalize_strict(item["title"])
    ))

    # Only preview five candidate topics. Does NOT produce notes.
    preview = candidates[:5]
    lines = [
        "GURKAN AI v4.4 - SALT OKUNUR KONU DENETİMİ",
        "=" * 54,
        f"Boş olmayan başlık: {len(titles)}",
        f"Katı normalizasyona göre tekrar grubu: {len(exact_norm_dupes)}",
        f"Aksan farkı olabilecek grup: {len(accent_dupes)}",
        f"Anahtar alanlarla eşleşen başlık: {len(candidates)}",
        "",
        "KATİ NORMALİZASYON TEKRARLARI (ilk 30 grup):",
    ]
    if exact_norm_dupes:
        for group in exact_norm_dupes[:30]:
            lines.append(" - " + " <=> ".join(group))
    else:
        lines.append(" - Yok")
    lines += ["", "AKSAN FARKI OLABİLECEKLER (ilk 30 grup; otomatik silinmez):"]
    if accent_dupes:
        for group in accent_dupes[:30]:
            lines.append(" - " + " <=> ".join(group))
    else:
        lines.append(" - Yok")
    lines += ["", "İLK 5 TEST ADAYI (yalnızca başlık önizlemesi; not üretilmedi):"]
    if preview:
        for i, item in enumerate(preview, 1):
            lines.append(f"{i}. {item['title']} [{'; '.join(item['groups'])}]")
    else:
        lines.append(" - Uygun eşleşme bulunamadı")
    lines += [
        "",
        "GÜVENLİK: Bu araç bilgi_uret_v43.py dosyasını çalıştırmaz.",
        "GÜVENLİK: Not üretmez; yalnızca rapor ve test-konu JSON dosyası oluşturur.",
        "UYARI: Anahtar kelime eşleşmesi doğruluk/kalite kanıtı değildir.",
    ]

    REPORT_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    CANDIDATE_FILE.write_text(json.dumps(preview, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n".join(lines))
    print(f"\nRapor kaydedildi: {REPORT_FILE.name}")
    print(f"5 test adayının listesi kaydedildi: {CANDIDATE_FILE.name}")
    print("Hiçbir bilgi notu üretilmedi; mevcut üretim betiği değiştirilmedi.")
    input("\nÇıkmak için Enter...")

if __name__ == "__main__":
    main()
