# -*- coding: utf-8 -*-
"""GURKAN AI Hub v7.4.5 - 9 modül tanılama ve güvenli smoke-test paketi.
Çalıştırma: python gurkan_ai_v7_4_5_modul_denetimi.py [uygulama_dosyasi.py]
Yalnızca geçici klasörde test verisi üretir; uygulama/veri dosyalarını değiştirmez.
"""
from __future__ import annotations
import ast, csv, importlib.util, json, socket, sys, tempfile, traceback
from datetime import datetime
from pathlib import Path

ROOT = Path.cwd()
APP = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "gurkan_ai_hub_v7_4_4_STABILIZASYON.py"
EXPECTED = [
    "1️⃣ B2B Müşteri Analizi & Teklif Motoru",
    "2️⃣ Medya & YouTube Stüdyosu",
    "3️⃣ Bilgi Bankası & RAG Merkezi",
    "4️⃣ E-Ticaret Katalog Ajanı",
    "5️⃣ Resmî Gazete Ajanı",
    "6️⃣ WhatsApp & Müşteri İletişim Ajanı",
    "7️⃣ Sözleşme & Fatura Analiz Ajanı",
    "8️⃣ Stok & Azalan Ürün Uyarısı",
    "9️⃣ Sosyal Medya Planlayıcısı",
]
results = []

def record(name, status, detail):
    results.append({"test": name, "status": status, "detail": str(detail)})
    print(f"{status:7} | {name} | {detail}")

def available(module):
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False

print("GURKAN AI v7.4.5 - MODÜL DENETİMİ")
print("=" * 72)
print(f"Uygulama: {APP}")
print(f"Çalışma klasörü: {ROOT}")

if not APP.exists():
    record("Uygulama dosyası", "FAIL", "Dosya bulunamadı. Dosya yolunu argüman olarak verin.")
    tree = None; source = ""
else:
    try:
        source = APP.read_text(encoding="utf-8")
        tree = ast.parse(source)
        compile(tree, str(APP), "exec")
        record("Python sözdizimi", "PASS", f"{len(source.splitlines())} satır başarıyla derlendi")
    except Exception as e:
        tree = None; source = ""
        record("Python sözdizimi", "FAIL", repr(e))

if tree:
    found = [label for label in EXPECTED if label in source]
    missing = [label for label in EXPECTED if label not in source]
    record("9 modül navigasyonu", "PASS" if not missing else "FAIL",
           f"{len(found)}/9 modül bulundu" + (f"; eksik: {missing}" if missing else ""))
    # Kırılgan sabit yollar ve eski Streamlit API kullanımları için uyarı
    hardcoded = [f"Satır {i}: {line.strip()}" for i, line in enumerate(source.splitlines(), 1)
                 if "D:\\\\GURKANUS27" in line or 'D:\\GURKANUS27' in line]
    record("Taşınabilir dosya yolları", "WARN" if hardcoded else "PASS",
           f"{len(hardcoded)} sabit Windows yolu bulundu" + (f"; örnek: {hardcoded[:2]}" if hardcoded else ""))
    legacy = [f"Satır {i}" for i, line in enumerate(source.splitlines(), 1) if "st.experimental_rerun" in line]
    record("Streamlit API güncelliği", "WARN" if legacy else "PASS",
           f"Eski experimental_rerun kullanımı: {len(legacy)}" + (f" ({', '.join(legacy)})" if legacy else ""))
    for label, markers in [
        ("Modül 2 - Medya/YouTube", ["cift_asamali_senaryo_uret", "generate_srt_from_text"]),
        ("Modül 3 - Bilgi Bankası/RAG", ["get_bilgi_bankasi_stats", "bilgi_bankasi_sor"]),
        ("Modül 5 - Resmî Gazete", ["rg_takip.py", "rg_takip_log.csv"]),
        ("Modül 7 - OCR", ["rapidocr_onnxruntime", "RapidOCR"]),
    ]:
        missing_markers = [m for m in markers if m not in source]
        record(label + " kod izi", "PASS" if not missing_markers else "FAIL",
               "beklenen kod izleri mevcut" if not missing_markers else f"eksik: {missing_markers}")

# Bağımlılıklar
for module, label in [("streamlit", "Streamlit"), ("pandas", "Pandas"), ("numpy", "NumPy"),
                      ("openai", "OpenAI istemcisi"), ("rapidocr_onnxruntime", "RapidOCR"), ("edge_tts", "Edge TTS")]:
    ok = available(module)
    # OCR ve Edge TTS isteğe bağlı özellikler; kurulu değilse BLOCKED olarak raporlanır.
    status = "PASS" if ok else ("BLOCKED" if module in ("rapidocr_onnxruntime", "edge_tts") else "FAIL")
    record("Bağımlılık - " + label, status, "kurulu" if ok else "bulunamadı")

# LM Studio erişimi - test isteği göndermez, yalnızca TCP portunu kontrol eder.
try:
    with socket.create_connection(("127.0.0.1", 1234), timeout=1.5):
        record("LM Studio yerel sunucu", "PASS", "127.0.0.1:1234 bağlantısı açık")
except OSError as e:
    record("LM Studio yerel sunucu", "BLOCKED", f"127.0.0.1:1234 erişilemiyor ({e})")

# Proje dosyalarının varlık kontrolü
for rel, label in [
    ("indeks/meta.json", "RAG indeks meta dosyası"),
    ("gurkan_bilgi.py", "RAG sorgu modülü"),
    ("jarvis_vectors.db", "Medya kaynak veritabanı"),
    ("rg_takip.py", "Resmî Gazete takip betiği"),
    ("rg_takip_log.csv", "Resmî Gazete takip günlüğü"),
    ("rg_taslaklar/ozet", "Resmî Gazete özet klasörü"),
]:
    p = ROOT / rel
    status = "PASS" if p.exists() else "BLOCKED"
    record("Dosya - " + label, status, "mevcut" if p.exists() else f"bulunamadı: {p}")

# Uygulama fonksiyonlarının güvenli çekirdek testleri
if APP.exists() and tree and available("streamlit"):
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("gurkan_ai_app_test", APP)
        app = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(app)
        record("Uygulama modülü import", "PASS", "Streamlit uygulaması ana ekranı çalıştırmadan yüklendi")
        try:
            import pandas as pd
            sample = pd.DataFrame({"Şirket": ["Test AŞ", "Demo Ltd", "Örnek BV"],
                                   "Bölüm": ["Teknoloji", "Perakende", "Hizmet"],
                                   "İlgili Kişi": ["Ada Test", "Can Demo", "Ece Örnek"],
                                   "Puan": [90, 60, 20], "Potansiyel": [9, 5, 2]})
            seg = app.musteri_segmentle(sample, puan_entrance=5)
            rep = app.rapor_olustur(sample, puan_entrance=5)
            assert len(seg["Yüksek"]) == 1 and len(seg["Orta"]) == 1 and len(seg["Düşük"]) == 1
            assert rep["segment_dagilimi"] == {k: len(v) for k, v in seg.items()}
            offer = app.teklif_olustur(sample.iloc[0].to_dict())
            assert "Ada Test" in offer["metin"]
            with tempfile.TemporaryDirectory(prefix="gurkan_ai_test_") as td:
                out = app.hub_ana_dongu(output_klasoru=td, df=sample, puan_entrance=5)
                assert out["toplam_musteri"] == 3 and out["teklif_sayisi"] == 1
                assert Path(out["rapor_dosyasi"]).exists()
            record("B2B çekirdek akışı", "PASS", "segmentasyon, rapor, teklif ve geçici çıktı doğrulandı")
        except Exception as e:
            record("B2B çekirdek akışı", "FAIL", repr(e))
        try:
            stamp = app.format_srt_timestamp(3661)
            srt = app.generate_srt_from_text("Merhaba dünya. Test başladı!")
            assert stamp == "01:01:01,000" and "-->" in srt and "Merhaba dünya" in srt
            record("Medya yardımcı fonksiyonları", "PASS", "SRT zaman damgası ve metin altyazısı doğrulandı")
        except Exception as e:
            record("Medya yardımcı fonksiyonları", "FAIL", repr(e))
        try:
            count = app.get_bilgi_bankasi_stats()
            record("Bilgi bankası sayaç fonksiyonu", "PASS", f"fonksiyon çalıştı; meta kayıt sayısı={count}")
        except Exception as e:
            record("Bilgi bankası sayaç fonksiyonu", "FAIL", repr(e))
    except Exception as e:
        record("Uygulama modülü import", "FAIL", repr(e))
else:
    record("Uygulama fonksiyon testleri", "BLOCKED", "Streamlit veya uygulama dosyası bulunamadı")

# Raporu proje içinde tarihli klasöre kaydet
out_dir = ROOT / "test_raporlari"
out_dir.mkdir(exist_ok=True)
stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
json_path = out_dir / f"v7_4_5_modul_denetimi_{stamp}.json"
md_path = out_dir / f"v7_4_5_modul_denetimi_{stamp}.md"
counts = {s: sum(1 for r in results if r["status"] == s) for s in ("PASS", "FAIL", "BLOCKED", "WARN")}
report = {"version": "7.4.5", "created_at": datetime.now().isoformat(), "app": str(APP),
          "working_directory": str(ROOT), "summary": counts, "results": results}
json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
lines = ["# GURKAN AI v7.4.5 - Modül Denetim Raporu", "", f"Tarih: {report['created_at']}",
         f"Uygulama: `{APP}`", "", f"**PASS:** {counts['PASS']} · **FAIL:** {counts['FAIL']} · **BLOCKED:** {counts['BLOCKED']} · **WARN:** {counts['WARN']}", "",
         "| Durum | Test | Detay |", "|---|---|---|"]
for r in results:
    lines.append(f"| {r['status']} | {r['test']} | {r['detail'].replace('|', '/')} |")
md_path.write_text("\n".join(lines), encoding="utf-8")
print("-" * 72)
print(f"ÖZET: {counts}")
print(f"Raporlar: {json_path}  |  {md_path}")
print("Not: BLOCKED, ilgili servis/dosya/isteğe bağlı bağımlılık mevcut olmadığı için o testin yapılamadığını belirtir; doğrudan kod hatası değildir.")
