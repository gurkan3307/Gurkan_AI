from pathlib import Path
import ast
import tempfile
import json
import importlib.util

APP = Path(__file__).with_name("gurkan_ai_hub_v7_6_2_RAG_KALITE.py")
source = APP.read_text(encoding="utf-8")
ast.parse(source)
checks = {
    "Sürüm v7.6.2": 'APP_VERSION = "v7.6.2"' in source,
    "RAG kalite denetim fonksiyonu": "def rag_kalite_denetimi(" in source,
    "Salt-okunur denetim açıklaması": "salt-okunur" in source,
    "JSON rapor indirme": "rag_kalite_rapor_indir" in source,
    "URL alanı kontrolü": "url_olmayan" in source,
    "Dosya varlığı kontrolü": "dosyasi_bulunan" in source,
    "Tekrar yol kontrolü": "muhtemel_tekrar_yol" in source,
    "Mevcut RAG soru-cevap akışı korunmuş": "bilgi_bankasi_sor(soru, k_degeri)" in source,
    "26.000 hedefi korunmuş": "26000" in source,
}
for name, ok in checks.items():
    print(f"[{'PASS' if ok else 'FAIL'}] {name}")
if not all(checks.values()):
    raise SystemExit(1)
print(f"SONUÇ: {sum(checks.values())}/{len(checks)} PASS")
