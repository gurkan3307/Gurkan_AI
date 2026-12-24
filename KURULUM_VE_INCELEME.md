# GURKAN AI - Kod Inceleme ve Guvenli Calistirma Paketi

## Pakette neler var?
- `gurkan_ai_guvenli_merkez.py`: Var olan yardimci scriptleri sirasiyla calistiran yeni merkez.
- `GURKAN_AI_Baslat.bat`: Windows icin secimli baslatici.
- `KURULUM_VE_INCELEME.md`: Kurulum ve mevcut kod inceleme notlari.

Bu paket mevcut scriptlerin yerine gecmez ve onlari degistirmez. Yeni merkez ayni klasorde bulunan `url_topla.py`, `kaynak_cek.py`, `not_uret.py` ve `bilgi_aktar.py` dosyalarini kullanir.

## Mevcut kod incelemesinde bulunanlar

1. `dongu.py`, `dur.txt` dosyasini baslangicta siliyor. Bu, kullanicinin durdurma isaretini onceden koymasi durumunda beklenmeyen davranis olusturabilir. Yeni merkez bu dosyayi silmez.
2. `dongu.py`, alt scriptlerin cikis kodlarini kontrol etmiyor. Yeni merkez hata kodunda sonraki asamalari durdurur.
3. `arsivle_v2.py`, notlari `_arsiv_v2_notlar` klasorune tasir ve `.islendi` dosyalarini siler. Yeni merkez bu scripti hic calistirmaz.
4. `kalan.py` sonucu yaklasik bir tahmindir; `ham - isaret - notlar` hesabini kesin kalan is olarak yorumlamayin.
5. `say.py` ve `gurkan_ai_hub_v5_1.py` sayimlari farkli seyleri sayiyor. Hub'in saydigi Markdown dosyalarini dogrudan "25.000 dogrulanmis bilgi" olarak yorumlamak dogru degildir.
6. `not_uret.py` alintiyi kaynak metinde arar ve bir dil modeline hakemlik yaptirir. Bu, yararli bir otomatik kontrol katmanidir; bagimsiz/harici dogrulama degildir. YAML'daki `model_hakem_onayli` ifadesi tek basina gercek dunyada dogrulugu kanitlamaz.
7. `bilgi_aktar.py`, varsayilan olarak onizleme yapar; `--apply` ile notlari Obsidian'a yazar. Hedefte ayni ad veya ayni icerik varsa atlar; mevcut dosyanin ustune yazmamak icin `xb` kullanir.
8. `url_topla.py` sitemap veya bir sayfadaki ayni alan adi baglantilarindan URL toplar. `kaynak_cek.py` robots.txt kontrolu yapar, ana metni cikarir ve 800 karakterden kisa metinleri atlar.
9. ZIP'teki Python dosyalari ve sonradan yuklenen uc dosya AST ile incelendiginde soz dizimi hatasi vermedi. Bu, gercek web/LM Studio/Vault calismasinin test edildigi anlamina gelmez.

## Guvenli merkez ne yapar?
- Oncelikle yardimci scriptleri, `siteler.txt`, vault yolunu, gerekli Python paketlerini ve LM Studio modelini kontrol eder.
- Varsayilan baslatma secenegi bir turdur.
- Istenirse yeni is kalmayana kadar devam eder.
- `dur.txt` mevcutsa baslamaz; bu dosyayi otomatik silmez.
- `Ctrl+C` ile durdurulabilir. Durdurma dosyasi calisan mevcut alt adim bitince kontrol edilir.
- `guvenli_merkez_log.txt` dosyasina calisma ciktilarini ekler.
- Arşivleme/silme scripti calistirmaz; kaynak notlarini otomatik tasimaz veya silmez.

## Kurulum
1. ZIP dosyasini ac.
2. Icinden `gurkan_ai_guvenli_merkez.py` ve `GURKAN_AI_Baslat.bat` dosyalarini `D:\\GURKANUS27 Yapay Zeka\\GURKAN_AI` klasorune kopyala.
3. Mevcut `.py` dosyalarini degistirme.
4. Once `GURKAN_AI_Baslat.bat` dosyasini ac ve `3` secenegiyle on kontrol yap.
5. On kontrol basarili olursa tekrar acip `1` secenegiyle tek tur dene.
6. Logu ve Obsidian'daki sonucu kontrol ettikten sonra gerekirse `2` ile otomatik devam secenegini kullan.

## Onemli
- `siteler.txt` proje klasorunde, `10 - Kaynak Kontrollu Bilgiler` ise belirtilen Obsidian vault icinde olmalidir.
- LM Studio Local Server `127.0.0.1:1234` adresinde calismali ve `qwen/qwen3-8b` modeli yuklu olmalidir.
- Bu paket kodu kullanicinin bilgisayarinda otomatik olarak degistirmez; dosyalari belirtilen klasore kullanici kopyalar.
- GitHub yedegi bu pakete dahil degildir. Kimlik bilgileri ve erisim izinleri ayarlanmadan otomatik uzak depoya yukleme yapilmamali.
