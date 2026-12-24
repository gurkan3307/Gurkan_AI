# GURKAN AI - Konu Listesi Denetimi (salt okunur)
# Bu araç konular.txt dosyasını SADECE okur; hiçbir dosyayı değiştirmez ve not üretmez.

from pathlib import Path
import re
import unicodedata
from collections import defaultdict

HERE = Path(__file__).resolve().parent
TOPIC_FILE = HERE / "konular.txt"

# Öncelik alanları: terimler yalnızca kelime/ifade sınırlarında aranır.
GROUPS = {
    "AI ve yerel modeller": [
        "yapay zeka", "makine öğrenmesi", "derin öğrenme", "sinir ağı",
        "büyük dil modeli", "dil modeli", "llm", "transformer", "rag",
        "retrieval augmented generation", "vektör veritabanı", "embedding",
        "prompt engineering", "lm studio", "model quantization"
    ],
    "Python ve yazılım": [
        "python", "programlama", "yazılım geliştirme", "yazılım mühendisliği",
        "git", "github", "api", "json", "veri yapısı", "algoritma",
        "hata ayıklama", "test otomasyonu", "komut satırı"
    ],
    "Otomasyon ve veri": [
        "otomasyon", "iş akışı", "web scraping", "web kazıma", "excel",
        "csv", "veri analizi", "veri bilimi", "veri tabanı", "etl",
        "robotik süreç otomasyonu", "raporlama", "selenium", "playwright"
    ],
    "Ürün ve gelir": [
        "iş modeli", "müşteri edinme", "satış otomasyonu", "dijital pazarlama",
        "serbest çalışma", "freelance", "girişimcilik", "ürün yönetimi",
        "müşteri ilişkileri yönetimi", "crm", "lead generation",
        "potansiyel müşteri", "fiyatlandırma", "teklif hazırlama"
    ],
    "Bilgi bankası ve arama": [
        "bilgi yönetimi", "bilgi grafiği", "bilgi bankası", "rag",
        "semantik arama", "anlamsal arama", "arama motoru", "bilgi erişimi",
        "obsidian", "chunking", "embedding", "vektör arama"
    ],
    "Teknik mühendislik": [
        "mikrodenetleyici", "mikroişlemci", "gömülü sistem",
        "elektronik devre", "sinyal işleme", "kontrol sistemi",
        "güç elektroniği", "sensör", "pcb", "devre tasarımı"
    ],
}

def normalize(s: str) -> str:
    s = s.casefold().replace("ı", "i")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r"[^\w]+", " ", s, flags=re.UNICODE)
    return re.sub(r"\s+", " ", s).strip()

def contains_phrase(title: str, phrase: str) -> bool:
    t, k = normalize(title), normalize(phrase)
    return bool(k and re.search(r"(?<!\w)" + re.escape(k) + r"(?!\w)", t))

def main():
    if not TOPIC_FILE.exists():
        print(f"HATA: {TOPIC_FILE.name} bu aracın bulunduğu klasörde bulunamadı.")
        print("Dosyayı konular.txt ile aynı klasöre koyup tekrar çalıştır.")
        return

    titles = [line.strip() for line in TOPIC_FILE.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    seen = {}
    duplicates = []
    for title in titles:
        key = normalize(title)
        if key in seen and seen[key] != title:
            duplicates.append((seen[key], title))
        else:
            seen.setdefault(key, title)

    scored = []
    for title in titles:
        matches = []
        for group, phrases in GROUPS.items():
            if any(contains_phrase(title, phrase) for phrase in phrases):
                matches.append(group)
        if matches:
            scored.append((len(matches), title, matches))

    # Gruplar arası kesişen konular üstte; eşitlikte alfabetik.
    scored.sort(key=lambda x: (-x[0], normalize(x[1])))

    print("=" * 64)
    print("GURKAN AI - KONU LİSTESİ DENETİMİ (SALT OKUNUR)")
    print("=" * 64)
    print(f"Boş olmayan başlık: {len(titles)}")
    print(f"Normalize edilmiş benzersiz başlık: {len(seen)}")
    print(f"Olası yazım/aksan tekrar çifti: {len(duplicates)}")
    print(f"İlgili anahtar alanlarla eşleşen başlık: {len(scored)}")
    print("\nALAN BAZINDA EŞLEŞME SAYILARI")
    for group, phrases in GROUPS.items():
        count = sum(1 for title in titles if any(contains_phrase(title, phrase) for phrase in phrases))
        print(f"- {group}: {count}")

    if duplicates:
        print("\nOLASI TEKRARLAR (ilk 30)")
        for a, b in duplicates[:30]:
            print(f"- {a}  <=>  {b}")

    print("\nÖNCELİKLİ ADAYLAR (ilk 60; bu bir otomatik öneri listesidir)")
    for i, (score, title, groups) in enumerate(scored[:60], 1):
        print(f"{i:02d}. {title}  [{'; '.join(groups)}]")

    print("\nGÜVENLİK: Bu araç yalnızca konular.txt dosyasını okudu.")
    print("Not üretmedi, başlıkları silmedi ve hiçbir dosyayı değiştirmedi.")
    print("Not: Anahtar kelime eşleşmesi kalite/doğruluk değerlendirmesi değildir.")

if __name__ == "__main__":
    main()
