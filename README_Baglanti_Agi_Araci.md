# GURKAN AI — Obsidian Bağlantı Ağı Aracı

## Neden bu araç?
Graph View'da yalnızca küçük bir yıldız kümesi görünmesi, sadece merkez notun bazı notlara bağlandığını; bilgi bankasının geri kalanının kendi aralarında henüz bağlantılı olmadığını gösterir. Bu araç, notların başlık/klasör/içerik kelimelerine göre bağlantı önerileri çıkarır ve istenirse notlara bağlantı bölümü ekler.

## Önemli sınırlar
- Araç yalnızca metin benzerliğine göre aday önerir. Her öneri anlamsal olarak doğru olmak zorunda değildir.
- Varsayılan çalışma **önizlemedir**; notları değiştirmez.
- `--apply` çalıştırılırsa değişecek dosyaların birebir yedeği vault klasörünün yanında oluşturulur.
- Kaynak doğruluğunu kontrol etmez; yalnızca Obsidian iç bağlantısı ekler.
- Bir notun bağlantılı olması, içeriğinin doğru olduğu anlamına gelmez.

## 1. Önizleme üret (önce bunu yap)
Windows CMD aç ve şunu çalıştır:

```cmd
cd /d "D:\GURKANUS27 Yapay Zeka\GURKAN_AI"
python gurkan_ai_baglantilari.py --vault "D:\GURKANUS27 Yapay Zeka\GURKAN_AI_Bilgi_Bankasi"
```

Bu komut, vault'un yanında `GURKAN_AI_Baglanti_Onizleme_....csv` adlı rapor oluşturur. Vault içindeki hiçbir Markdown dosyasını değiştirmez.

## 2. CSV'yi kontrol et
Excel ile aç. `source_path` kaynak notu, `target_path` önerilen hedef notu, `similarity_score` metin benzerliğini gösterir. Bunlar öneridir; yanlış görünen bağlantıları uygulamadan önce işaretle.

## 3. Bağlantıları uygula (yalnızca önizlemeyi kabul edersen)
```cmd
python gurkan_ai_baglantilari.py --vault "D:\GURKANUS27 Yapay Zeka\GURKAN_AI_Bilgi_Bankasi" --apply
```

İşlem öncesinde vault'un yanında `GURKAN_AI_Baglanti_Yedek_...` klasörü oluşturulur. Her nota `## İlgili notlar (otomatik öneri)` bölümü eklenir veya bu aracın önceki bölümü güncellenir. Notların diğer içeriği korunur.

İstersen daha fazla bağlantı için `--links 4`; daha sıkı seçim için `--min-score 0.08` kullanabilirsin.

## Geri alma
Yedek klasöründeki dosyaları aynı göreli yollarla asıl vault'a geri kopyalamak, değişen dosyaların önceki sürümlerini geri getirir. Geri yüklemeden önce uygulamayı kapat.
