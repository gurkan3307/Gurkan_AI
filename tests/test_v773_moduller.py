"""v7.7.3 Modül Testleri
gurkan_ai_hub_v7_7_3.py ve 5 yeni modülün:
- Sözdizimi (syntax)
- Import
- Temel yardımcı fonksiyonları (CRM kayıt/okuma, finans anomali hesabı, HTML paket üretimi)

pytest/unittest ile çalıştırılıp doğrulanır.
"""

import sys
import os
import importlib
import json
import ast
from pathlib import Path

# Add project root to path
sys.path.insert(0, os.path.dirname(__file__).replace("\\tests", ""))

# Test 1: Ana hub dosyası syntax check
def test_hub_import():
    """gurkan_ai_hub_v7_7_3.py syntax check (streamlit import nedeniyle tam import desteklemez)."""
    # Sadece dosya varlığını ve syntax'ının kontrol edilmesini sağla
    # (streamlit ve project-specific import'lar pytest ortamında çalışmaz)
    hub_path = Path("gurkan_ai_hub_v7_7_3.py")
    assert hub_path.exists(), "Hub dosyası bulunamadı"
    with open(hub_path, "r", encoding="utf-8") as f:
        ast.parse(f.read())
    print("✅ Hub dosyası syntax check passed (syntax only)")


# Test 2: Modüller import edilebilir
def test_modul_imports():
    """5 yeni modül import edilebilir olmalı."""
    modules = [
        "modules.finans_anomali",
        "modules.kurumsal_paketleyici",
        "modules.mini_crm",
        "modules.uzman_ajanlar",
        "modules.sektorel_chatbot",
    ]
    for mod_name in modules:
        try:
            __import__(mod_name)
            print(f"✅ {mod_name} import successful")
        except Exception as e:
            print(f"❌ {mod_name} import failed: {e}")
            raise AssertionError(f"{mod_name} import failed")


# Test 3: Modüllerdeki ana fonksiyonlar var
def test_required_functions():
    """Her modülün_required_functions içermesi gereken fonksiyonları kontrol et."""
    func_checks = {
        "modules.finans_anomali": ["dosya_yukle", "temel_istatistikler", "anomali_tespiti", "grafik_ciz", "rapor_olustur", "main"],
        "modules.kurumsal_paketleyici": ["html_raporu_olustur", "indir_linki", "main"],
        "modules.mini_crm": ["musteri_ekle", "durum_guncelle", "ai_takip_mesaji_uret", "main"],
        "modules.uzman_ajanlar": ["uzman_yanit_uret", "bilgi_bankasi_sor", "main"],
        "modules.sektorel_chatbot": ["sektoral_prompt_olustur", "main"],
    }

    for mod_name, required in func_checks.items():
        mod = __import__(mod_name, fromlist=[""])
        for func in required:
            assert hasattr(mod, func), f"{mod_name}.{func} fonksiyonu bulunamadı"
        print(f"✅ {mod_name} all required functions present")


# Test 4: CRM JSON kaydet/okuma testi
def test_crm_functions():
    """mini_crm CRM kayıt ve okuma fonksiyonlarını test et."""
    from modules import mini_crm

    # Boş durumda listele
    musteriler = mini_crm.musteri_listele()
    assert isinstance(musteriler, list), "musteri_listele liste döndürmelı"

    # Yeni müşteri ekle
    yeni = mini_crm.musteri_ekle("Test Firma", "Ahmet Yılmaz", "555-1234", "ahmet@test.com")
    assert yeni["firma_adi"] == "Test Firma"
    assert yeni["durum"] == "Bekliyor"
    assert yeni["ilgi_kişi"] == "Ahmet Yılmaz"

    # Müşteri sayısı 1 olmalı
    musteriler = mini_crm.musteri_listele()
    assert len(musteriler) == 1, f"Beklenen 1 müşteri, {len(musteriler)} bulundu"

    # Durum güncelle
    guncellenen = mini_crm.durum_guncelle(1, "Onaylandı")
    assert guncellenen["durum"] == "Onaylandı"

    # Temizle - JSON dosyasını sil
    if os.path.exists("gurkan_ai_crm.json"):
        os.remove("gurkan_ai_crm.json")

    print("✅ CRM fonksiyonları testi passed")


# Test 5: Finans modülü testi
def test_finans_functions():
    """finans_anomali modülü fonksiyonlarını test et."""
    from modules import finans_anomali

    # temel_istatistikler with dummy data
    import pandas as pd
    df = pd.DataFrame({"fiyat": [100, 200, 300, 1000, 150], "miktar": [10, 20, 15, 5, 30]})
    istatistik = finans_anomali.temel_istatistikler(df)
    assert "satır_sayısı" in istatistik
    assert "sütun_sayısı" in istatistik
    assert "ortalama" in istatistik

    # anomali_tespiti
    anomali = finans_anomali.anomali_tespiti(df, z_ebkigi=2.0)
    assert isinstance(anomali, pd.DataFrame)

    print("✅ Finans fonksiyonları testi passed")


# Test 6: HTML raporu üretimi testi
def test_html_raporu():
    """kurumsal_paketleyici HTML raporu üretimi."""
    from modules import kurumsal_paketleyici

    html = kurumsal_paketleyici.html_raporu_olustur(
        firma_adi="Test AŞ",
        baslik="Test Rapor",
        icerik="<p>Bu bir test raporudur.</p>"
    )
    assert "<!DOCTYPE html>" in html or "<html" in html
    assert "Test AŞ" in html
    assert "Test Rapor" in html

    print("✅ HTML raporu testi passed")


if __name__ == "__main__":
    print("=" * 60)
    print("v7.7.3 Modül Testleri Başlıyor")
    print("=" * 60)

    test_hub_import()
    test_modul_imports()
    test_required_functions()
    test_crm_functions()
    test_finans_functions()
    test_html_raporu()

    print("=" * 60)
    print("✅ TÜM TESTLER BAŞARIYLA TAMAMLANDI")
    print("=" * 60)