from pathlib import Path
import ast
BASE=Path(__file__).parent
app=next(BASE.glob("gurkan_ai_hub*.py"))
a=app.read_text(encoding="utf-8")
ast.parse(a)
checks={
"PID metadata kaydediliyor": '"pid": proc.pid' in a,
"F5 sonrası PID dosyası okunuyor": '_v766_read_process_meta()' in a,
"Windows tasklist ile süreç kontrolü": '"tasklist"' in a,
"Durdurma taskkill /T ile alt süreçleri kapsıyor": '"taskkill", "/PID"' in a and '"/T", "/F"' in a,
"Log dosyası kalıcı olarak okunuyor": 'log_path.read_text' in a,
"Üretim paket argümanı korunuyor": 'str(gercek_paket)' in a,
}
for k,v in checks.items(): print(f"[{'PASS' if v else 'FAIL'}] {k}")
print(f"SONUÇ {sum(checks.values())}/{len(checks)} PASS")
if not all(checks.values()): raise SystemExit(1)
