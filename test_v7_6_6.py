from pathlib import Path
import ast
BASE = Path(__file__).parent
app = BASE / "gurkan_ai_hub_v7_6_5_ESNEK_PAKET.py"
runner = BASE / "gurkan_ai_bilgi_uret_v7_6_5.py"
a = app.read_text(encoding="utf-8")
r = runner.read_text(encoding="utf-8")
checks = {
    "Uygulama sözdizimi": True,
    "Üretici sözdizimi": True,
    "Durdurma düğmesi var": "v766_stop_generation" in a and "aktif_proc.terminate()" in a,
    "Log anlık izleme için unbuffered": '"-u", str(runner_path)' in a,
    "ASCII User-Agent": 'GurkanAI-KnowledgeBase' in r and 'kişisel bilgi bankası' not in r,
    "Vikipedi işçi sayısı 8": "HIZLI_ISCI = 8" in r,
    "Qwen bekleme 3 deneme": "LLM_BEKLE_DENEME = 3" in r,
    "Qwen tek işçi korunuyor": "LLM_ISCI = 1" in r,
    "Seçilen paket argümanı aktarılıyor": "str(gercek_paket)" in a,
}
ast.parse(a)
ast.parse(r)
for k,v in checks.items():
    print(f"[{'PASS' if v else 'FAIL'}] {k}")
print(f"SONUÇ {sum(checks.values())}/{len(checks)} PASS")
if not all(checks.values()):
    raise SystemExit(1)
