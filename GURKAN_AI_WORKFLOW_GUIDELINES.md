# GURKAN AI – Kalıcı Dosya Oluşturma ve İş Akışı Kuralları

## 1️⃣ Ana Proje Dizini
Tüm kalıcı (nihai) proje dosyaları aşağıdaki kök dizinde ve gerekirse uygun alt klasörlerde bulunmalıdır:

```
D:\GURKANUS27 Yapay Zeka\GURKAN_AI
```

---

## 2️⃣ Kalıcı Dosyalar
- **Python, JSON, YAML, Markdown, konfigürasyon ve benzeri proje artefaktları** doğrudan **ana proje dizininde** veya proje yapılandırmasına uygun **alt klasörlerde** (`src/`, `config/`, `data/`, `docs/` vb.) oluşturulmalıdır.
- **İsim çakışması** durumunda **asla üzerine yazmayın**; önce kullanıcı onayı alın.

---

## 3️⃣ Worktree / Geçici Klasörler
- Antigravity **Worktree** (`<appDataDir>\brain\…`) sadece **geçici analiz**, **test** ve **izole geliştirme** süreçleri için kullanılacaktır.
- **Geçici dosyalar** (`*_temp_*.py`, `tmp_*.json`, test çıktıları vb.) **nihai çıktı olarak bırakılmayacak**; iş bitiminde temizlenir.
- **Geçici klasörlerde** oluşturulan dosyalar **otomatik olarak proje köküne taşınmayacak**.

---

## 4️⃣ Dosya Oluşturma / Taşıma Bildirimi
- Her dosya oluşturma, taşıma veya güncelleme işleminden **tam dosya yolu** (`D:\GURKANUS27 Yapay Zeka\GURKAN_AI\…`) bildirilmelidir.
- Bildirim şablonu:
  - Oluşturuldu: <tam‑dosya‑yolu>
  - Durum: Başarıyla oluşturuldu.
  - Doğrulama: Dosya mevcut ve içerik kontrolü başarılı.

---

## 5️⃣ Üst‑Üzerine Yazma Politikası
- **Mevcut bir dosyanın üzerine yazma** talebi geldiğinde **kullanıcıdan kesin onay** alınmalıdır.
- Onay alınmadan hiçbir mevcut dosya değiştirilemez, silinemez veya yeniden adlandırılamaz.

---

## 6️⃣ Doğrulama ve İçerik Kontrolü
- Dosya yaratıldıktan hemen sonra:
  1. Dosyanın **varlığı** (`os.path.exists`) kontrol edilir.
  2. İçerik tipine göre **geçerlilik** doğrulanır:
     - **JSON/YAML** → `json.load` / `yaml.safe_load` (syntax‑error olmamalı).
     - **Markdown/Python** → okunabilirlik (UTF‑8) ve temel sözdizim kontrolü (optional).
- Başarılı doğrulama raporu aynı bildirim şablonuna eklenir.

---

## 7️⃣ Geçici Test Dosyalarının Temizliği
- İş akışı sonunda **geçici test dosyaları** (`test_*.py`, `*_tmp_*.py`, `tmp/*.json` vb.) **silinir**.
- **Kalıcı dosyalar** (proje kodu, konfigürasyon, veri şemaları vb.) **silinmez**; yalnızca temizleme talebi gelirse ve kullanıcı onay verirse silinir.

---

## 8️⃣ Proje Dışı Dizinlerde Değişiklik Yapmama
- **Ana proje kökü dışındaki** (`C:\`, `D:\`, network paylaşımları, vb.) **dizinlerde** dosya oluşturma, taşıma, silme veya yeniden adlandırma **asla** yapılmayacaktır.
- Böyle bir ihtiyaç ortaya çıktığında **önceden kullanıcı izni** zorunludur.

---

## 9️⃣ Uygulama ve İzleme
- **Her adım** (dosya yaratma, taşıma, temizlik) yukarıdaki kurallara tam uyumlu bir **log** kaydıyla raporlanır.
- Gerekli **onay akışları** (ör. üzerine yazma, dış dizin erişimi) otomatik olarak **prompt** ile sorulur; kullanıcı yanıtı alınana kadar ilerlenmez.

---

*Bu kurallar, GURKAN AI projesinin tutarlı, güvenli ve sürdürülebilir bir dosya yönetimi süreciyle geliştirilmesini sağlar.*
