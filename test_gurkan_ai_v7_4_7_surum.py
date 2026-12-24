# -*- coding: utf-8 -*-
"""GURKAN AI v7.4.7 sürüm tutarlılığı testi. Uygulamayı başlatmaz."""
from pathlib import Path
import ast, re, sys
app = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).with_name("gurkan_ai_hub_v7_4_7_SURUM_SISTEMI.py")
checks=[]
def check(name, ok, detail):
    checks.append(bool(ok)); print(f"{'PASS' if ok else 'FAIL'} | {name} | {detail}")
if not app.exists():
    check("Uygulama dosyası", False, str(app))
else:
    source=app.read_text(encoding="utf-8")
    try:
        ast.parse(source); compile(source, str(app), "exec"); check("Python sözdizimi", True, f"{len(source.splitlines())} satır")
    except Exception as e:
        check("Python sözdizimi", False, repr(e))
    m=re.search(r'^APP_VERSION\s*=\s*[\"\']([^\"\']+)', source, re.M)
    version=m.group(1) if m else None
    check("Tek sürüm kaynağı", version == "v7.4.7", f"APP_VERSION={version}")
    check("Sekme başlığı", 'page_title=f"GURKAN AI Hub {APP_VERSION}"' in source, "Sekme APP_VERSION kullanıyor")
    check("B2B ana sayfa", 'st.write(f"""' in source and '## GURKAN AI Hub {APP_VERSION} - B2B Modülü' in source, "Markdown f-string olarak sürümü çözüyor")
    check("Modül başlıkları", source.count('{APP_VERSION}') >= 10, f"{source.count('{APP_VERSION}')} dinamik sürüm kullanımı")
    check("Eski sabit sürüm kalıntıları", 'GURKAN AI Hub v7.2' not in source and 'GURKAN AI Hub v7.4.6' not in source , "Eski sürüm metinleri kontrol edildi")
print('-'*68)
p=sum(checks); print(f"SONUÇ: {p} PASS / {len(checks)-p} FAIL / {len(checks)} TEST")
sys.exit(0 if checks and all(checks) else 1)
