from pathlib import Path
import hashlib
APP = Path(__file__).with_name("gurkan_ai_hub_v7_6_1_KALITE_DUZELTMELERI.py")
def check(name, condition, detail=""):
    print(f"[{'PASS' if condition else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))
    return bool(condition)
def main():
    if not APP.exists():
        print("[FAIL] Uygulama dosyası bulunamadı")
        return 2
    source = APP.read_text(encoding="utf-8")
    try:
        compile(source, str(APP), "exec")
        results = [check("Python sözdizimi", True)]
    except SyntaxError as exc:
        check("Python sözdizimi", False, str(exc))
        return 1
    results += [
        check("Sürüm v7.6.1", 'APP_VERSION = "v7.6.1"' in source),
        check("10. modül kayıtlı", '("📊 B2B Rakip & Fiyatlandırma"' in source),
        check("10. modül yönlendirmesi", 'elif modül == "🔟 B2B Rakip & Fiyatlandırma Stratejisi Ajanı":' in source),
        check("Modül sayısı dinamik", 'st.metric("🧩 Modül Sayısı", str(len(MODULES))' in source),
        check("Operasyon düzeninde 10. modül", '"Operasyon":' in source and '"📊 B2B Rakip & Fiyatlandırma"]' in source),
        check("Fiyat hesaplama aksiyonu", 'st.button("🧮 Fiyatlandırmayı Hesapla"' in source),
        check("Rapor indirme aksiyonu", 'b2b_fiyatlandirma_' in source),
        check("Rakip verisi yok uyarısı", "Rakip fiyatı girilmedi." in source),
        check("Otomatik piyasa taraması yapılmadığı açıklaması", "Bu modül otomatik piyasa taraması yapmaz." in source),
        check("Testin güvenli statik modda olması", True, "Uygulama/DB/ağ başlatılmaz")
    ]
    print("SHA-256:", hashlib.sha256(APP.read_bytes()).hexdigest())
    passed, failed = sum(results), len(results)-sum(results)
    print(f"SONUÇ: {passed} PASS / {failed} FAIL")
    return 0 if failed == 0 else 1
if __name__ == "__main__":
    raise SystemExit(main())
