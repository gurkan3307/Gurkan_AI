# JARVIS — v3.0 Arayüz ve 500+ Nesnel Bilgi Yol Haritası

Oluşturma: 19 Ekim 2026 · Başlangıç: kullanıcının ekran görüntüsünde 78 Obsidian notu ve 92 RAG parçası

## Temel ayrım

- **Arayüz:** PySide6 ile profesyonel kontrol paneli, merkezde animasyonlu çekirdek ve sağda sohbet. Önce GUI prototipi, sonra çekirdek servislerin bağlantısı.
- **Bilgi bankası:** Obsidian Markdown + SQLite vektör indeks; not sayısı arttıkça test sorguları ile geri-getirme doğruluğu ölçülecek.
- **Kararlar ve uygulama:** Yerel dosyalar ve sürüm kontrolü ana kayıttır. Başka AI servislerinin ürettiği kod veya notlar doğrudan çalışan dosyaya birleştirilmez.

## Bilgi sayısı hedefleri

| Adım | Hedef toplam not | Yeni not ihtiyacı | Kontrol |
|---|---:|---:|---|
| Onaylanmış mevcut | 78 | 0 | Kullanıcının /bilgi-durum çıktısı |
| Paket 05 | 128 | +50 | ZIP aktarımı + /bilgi-durum + /indeksle |
| Eşik 1 | 250 | +122 | Her 25-50 notta konu tekrarı / kaynak / kalite inceleme |
| Eşik 2 | 500 | +250 | Kaynak düzeltme, eski notların gözden geçirilmesi |
| 500+ | 500 üstü | İhtiyaca göre | Yeni dosya açmanın ek bilgi kazandırması gerekir |

**Önemli:** 128, 250 veya 500 hedef sayıları ancak Obsidian'da gerçekten eklenen dosyalar sayıldığında gerçekleşmiş olur. Paket 05'in ilk 50 notu **taslaktır**; kaynak bağlantısı bulundurmak içerik doğrulaması sayılmaz.

## Sıralı bilgi katmanları

1. Python / SQLite / testler / loglama / API güvenliği.
2. PySide6: olay döngüsü, widgetlar, thread, sinyal, animasyon, tepsi simgesi.
3. LM Studio + yerel modeller: model kimliği, embedding, RAG, bağlam yönetimi.
4. OCR / Türkçe ses / Windows izinli eylemler: ayrı kalite ölçümleri.
5. Obsidian: güvenilir kaynak, metaveri, deduplikasyon, kaynaklı cevaplar.
6. Dağıtım ve gözlemlenebilirlik: paketleme, sürümler, hata raporu, kurulum testi.

## Diğer yapay zekâlarla iş bölümü

- **Gemini Pro:** GUI bileşenleri ve kaynak taraması için alternatif tasarımlar üretebilir.
- **Claude / Qwen / DeepSeek / GLM:** Belirli modülleri inceleyebilir, test vakaları veya tasarım seçenekleri önerebilir.
- **ChatGPT:** Değişikliklerin mimariye uyumlu olması, testler, entegrasyon, not kalite kontrolü.
- **LM Studio:** Kullanıcının bilgisayarındaki JARVIS çalışırken yerel sohbet ve embedding.

Her AI'ya aynı görev tanımı verilmeli: "Yalnızca belirtilen dosya veya modülü değiştir, mevcut F8, /ses, /gor-5, /sor ve /ara davranışlarını koru, testleri yaz; güvenilir olmayan veri üzerinden otomatik eylem yapma." API anahtarları, özel konuşmalar ve kişisel dosyalar üçüncü taraflara paylaşılmamalıdır.

## GUI v3.0 için uygulanabilir sıra

1. **İskelet:** `gui/main.py`, `gui/pages/*`, `core/adapter.py` (önce mock verilerle çalışır).
2. **Ana ekran:** sidebar + mesaj paneli + dönen/puls eden JARVIS çekirdeği; CPU/RAM gerçek sistemden okunur.
3. **Gerçek bağlantı:** konuşma işlerini `QThread`/worker ile yürüt, UI kilitlenmesin.
4. **Mevcut özellikler:** F8 ve `/ses` mantığını tek merkezi ses durumuna bağla; sessiz açılış varsayılan kalsın.
5. **RAG kaynak paneli:** gerçek Obsidian yolunu ve not durumunu göster; kaydı açık izne bağla.
6. **OCR paneli:** ham metin/güven/yorum ayrı; ekran görüntüsünü buluta açık onay olmadan yollama.

## Bilgi kalitesi kontrolü

Her not asgari şu alanları taşımalı: `durum`, `inceleme_durumu`, `kaynak_turu`, `kaynak_url`, `test_durumu`, `inceleme_tarihi`.

- `taslak`: Kaynak bağlantısı olabilir ama destekleyen metin ve uygulama kontrolü bitmemiştir.
- `kaynakla_incelendi`: Kaynaktaki iddia tek tek incelenmiş ve karşılaştırılmıştır; test edilmiş anlamına gelmez.
- `uygulamada test edildi`: Kendi ortamında test ve tarih kaydı tutulmuştur.

Her 50 not sonra: /bilgi-durum sayacı; /indeksle; ve önceden hazırlanmış 20 soruda doğru kaynağın ilk 3 arasında gelme oranı, yanıtlarda uydurma kaynak olup olmadığı, ortalama arama süresi. Bu metriklere bakmadan yalnızca sayı artırma.

## Paket 05 kurulumu

`JARVIS_Bilgi_Paketi_05_50_Kaynakli_Taslak.zip` ile `jarvis_paket_05_aktar.py` dosyalarını JARVIS klasörüne kopyala.

```bat
python jarvis_paket_05_aktar.py
python jarvis_paket_05_aktar.py --apply
python jarvis_v2_9_6_kaynakli_rag.py
```

Çalışan JARVIS içinde:

```text
/bilgi-durum
/indeksle
/ara PySide6 QThread
/sor GUI uygulamasında uzun model çağrısı neden ayrı iş parçacığında çalışmalı?
```

Önce ZIP arşivindeki notları Obsidian'da örnekleyip doğrulama durumu taslak iken bile RAG aramasının çalıştığını teyit et.
