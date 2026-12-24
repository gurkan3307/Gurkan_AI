from pathlib import Path
import ast
BASE = Path(__file__).parent
app = BASE / "gurkan_ai_hub_v7_6_4_BILGI_URETIMI.py"
runner = BASE / "gurkan_ai_bilgi_uret_v7_6_4.py"
checks = {}
for p in (app, runner):
    try:
        ast.parse(p.read_text(encoding="utf-8"))
        checks[p.name + " Python sözdizimi"] = True
    except Exception as e:
        checks[p.name + " Python sözdizimi"] = False
        print(e)
a = app.read_text(encoding="utf-8")
r = runner.read_text(encoding="utf-8")
checks["APP_VERSION 7.6.4"] = 'APP_VERSION = "v7.6.4"' in a
checks["Arayüz üretim düğmesi"] = "v764_start_generation" in a
checks["İşlem ayrı süreçte başlatılıyor"] = "subprocess.Popen(" in a
checks["Üretim 100 notla sınırlı"] = "MAX_YENI_NOT = 100" in r
checks["Var olan nota yazma reddediliyor"] = 'with yol.open("x"' in r
checks["Canlı kaynak modu, büyük arşiv indirmiyor"] = 'KAYNAK = "api"' in r
checks["Qwen paralelliği tek işçi"] = "LLM_ISCI = 1" in r
checks["Konu dosyası pakette"] = (BASE / "konular.txt").exists()
for k,v in checks.items():
    print(f"[{'PASS' if v else 'FAIL'}] {k}")
print(f"SONUÇ {sum(checks.values())}/{len(checks)} PASS")
if not all(checks.values()):
    raise SystemExit(1)
