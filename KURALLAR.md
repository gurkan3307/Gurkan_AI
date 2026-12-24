# GURKAN AI - Araç Kuralları

Her yapay zeka aracı (Claude Code, DeepSeek harness, başkası) işe başlamadan önce bu dosyayı okur.

## 1. Tek yazar
Aynı anda yalnızca bir araç dosya yazar. Görev verilmeyen araçlar salt okunurdur.

## 2. Korunan dosyalar (düzenleme, silme, yeniden adlandırma yasak)
- gurkan_bilgi.py
- sor_v2.py
- indeksle_v2.py
- jarvis_v2_9_7_bilgi_cekirdegi.py
- CLAUDE.md, KURALLAR.md, .gitignore

Bunlarda değişiklik gerekiyorsa değiştirme. Önerini metin olarak yaz, Gurkan karar versin.
Yeni özellik yeni dosyaya ya da yeni sürüm adına yazılır (örnek: jarvis_v2_9_8_*.py).

## 3. Yasak işlemler
- Dosya silmek (del, rm, rmdir, Remove-Item, os.remove, shutil.rmtree). Gereksizse _cop klasörüne taşı.
- GURKAN_AI_Bilgi_Bankasi içindeki mevcut notları değiştirmek. Yalnızca Taslaklar klasörüne yeni not yazılabilir.
- indeksle_v2.py çalıştırmak, indeks/ klasörüne yazmak. Bunu yalnızca Gurkan normal cmd'den yapar.
- Karantina, indeks_yedek*, GURKAN_AI_TEMIZLIK_RAPORU_* klasörlerine dokunmak.
- API anahtarı, .bat dosyası ve *.db dosyalarının içeriğini göstermek ya da kopyalamak.

## 4. Git
- İş başlamadan önce `git status -s` çalıştır. Temiz değilse dur, Gurkan'a söyle.
- İş bitince `git diff --stat` çıktısını göster. Commit'i Gurkan yapar.
- Başka aracın değişikliğini geri alma. Çakışma varsa Gurkan'a bildir.

## 5. Bilgi notu kuralları
- Resmî metin dışında bir kaynaktan (blog, haber, yansıma site) alınan bilgi `durum: taslak_birincil_kaynakla_karsilastirilmadi` olur.
- "dogrulanmis: true" yazılmaz. Doğrulamayı yalnızca Gurkan, birincil kaynakla karşılaştırarak yapar.
- Her notta kaynak URL'si, tarih ve lisans notu bulunur. Bilmediğin bilgiyi yazma, "bilinmiyor" yaz.

## 6. Bitirirken
Üç cümleyle özet ver: ne yaptın, hangi dosyalar değişti, neyi yapmadın.
