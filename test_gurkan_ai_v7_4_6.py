# -*- coding: utf-8 -*-
"""GURKAN AI v7.4.6 hızlı regresyon testi.
Kullanım: python test_gurkan_ai_v7_4_6.py [uygulama_dosyasi.py]
Bu test uygulamayı başlatmaz ve proje verilerini değiştirmez.
"""
from pathlib import Path
import ast
import sys

APP = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).with_name("gurkan_ai_hub_v7_4_6_STABILIZASYON.py")
checks = []
def check(label, ok, detail):
    checks.append(bool(ok))
    print(f"{'PASS' if ok else 'FAIL'} | {label} | {detail}")

print("GURKAN AI v7.4.6 HIZLI TEST")
print("=" * 68)
if not APP.exists():
    check("Uygulama dosyası", False, f"Bulunamadı: {APP}")
else:
    source = APP.read_text(encoding="utf-8")
    try:
        tree = ast.parse(source)
        compile(tree, str(APP), "exec")
        check("Python sözdizimi", True, f"{len(source.splitlines())} satır derlendi")
    except Exception as exc:
        tree = None
        check("Python sözdizimi", False, repr(exc))
    if tree is not None:
        check("Proje kökü", "BASE_DIR = Path(__file__).resolve().parent" in source,
              "Dosya yolları uygulamanın bulunduğu klasöre bağlandı")
        check("RAG meta yolu", 'BASE_DIR / "indeks" / "meta.json"' in source,
              "Çalışma dizinine bağımlı değil")
        check("Vektör veritabanı yolu", 'BASE_DIR / "jarvis_vectors.db"' in source,
              "Proje klasöründen çözülüyor")
        check("Resmî Gazete alt süreci", '[sys.executable, str(BASE_DIR / "rg_takip.py")]' in source,
              "Aynı sanal ortamın Python yorumlayıcısı kullanılıyor")
        check("Resmî Gazete çalışma klasörü", 'cwd=str(BASE_DIR)' in source,
              "Sabit Windows yolu kaldırıldı")
        check("Streamlit rerun API", "st.experimental_rerun" not in source and "st.rerun()" in source,
              "Güncel rerun çağrısı kullanılıyor")
        check("Sürüm etiketi", "GURKAN AI Hub v7.4.6" in source,
              "Sayfa başlığı güncellendi")
print("-" * 68)
passed = sum(checks)
print(f"SONUÇ: {passed} PASS / {len(checks)-passed} FAIL / {len(checks)} TEST")
print("Not: Bu hızlı test statik kontrollerdir; tüm modüllerin canlı uçtan uca testi değildir.")
sys.exit(0 if checks and all(checks) else 1)
