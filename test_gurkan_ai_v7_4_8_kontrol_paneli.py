from pathlib import Path
import ast
import sys

APP = Path(__file__).with_name("gurkan_ai_hub_v7_4_8_KONTROL_PANELI.py")

def main():
    if not APP.exists():
        print(f"FAIL | Uygulama dosyası bulunamadı: {APP.name}")
        return 1

    source = APP.read_text(encoding="utf-8")
    checks = [
        ("Python sözdizimi", lambda: ast.parse(source)),
        ("Merkezi sürüm v7.4.8", lambda: 'APP_VERSION = "v7.4.8"' in source),
        ("Sekme başlığı merkezi sürümü kullanıyor", lambda: 'page_title=f"GURKAN AI Hub {APP_VERSION}"' in source),
        ("Kontrol paneli menüde", lambda: '"🏠 Genel Kontrol Paneli"' in source),
        ("Kontrol paneli ekranı tanımlı", lambda: 'if modül == "🏠 Genel Kontrol Paneli":' in source),
        ("Dokuz mevcut modül korunmuş", lambda: all(x in source for x in [
            "1️⃣ B2B", "2️⃣ Medya", "3️⃣ Bilgi", "4️⃣ E-Ticaret",
            "5️⃣ Resmî Gazete", "6️⃣ WhatsApp", "7️⃣ Sözleşme",
            "8️⃣ Stok", "9️⃣ Sosyal"
        ])),
        ("LM Studio adresi korunmuş", lambda: "http://127.0.0.1:1234/v1" in source),
    ]

    passed = failed = 0
    print("GURKAN AI v7.4.8 KONTROL PANELİ TESTİ")
    print("-" * 58)
    for name, test in checks:
        try:
            result = test()
            if result is False:
                raise AssertionError("Kontrol koşulu sağlanmadı")
            print(f"PASS | {name}")
            passed += 1
        except Exception as exc:
            print(f"FAIL | {name} | {exc}")
            failed += 1
    print("-" * 58)
    print(f"SONUÇ: {passed} PASS / {failed} FAIL / {len(checks)} TEST")
    print("Not: Bu statik kontroldür; Streamlit arayüzü ve LM Studio canlı bağlantı testi değildir.")
    return 0 if failed == 0 else 1

if __name__ == "__main__":
    raise SystemExit(main())
