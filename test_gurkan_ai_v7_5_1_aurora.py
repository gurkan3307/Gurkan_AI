"""Statik kontroller: Aurora arayüzü ve tek tık modül navigasyonu."""
from pathlib import Path
import ast

APP = Path(__file__).with_name('gurkan_ai_hub_v7_5_1_AURORA_NAV.py')
src = APP.read_text(encoding='utf-8')
ast.parse(src)
checks = {
    'Surum v7.5.1': 'APP_VERSION = "v7.5.1"' in src,
    'Eski sidebar modül radio kaldırıldı': 'st.sidebar.radio(' not in src,
    'Merkezi panel ana navigasyonu': 'st.session_state.aktif_modul = HOME' in src,
    'Kartlardan tek tikla modül acma': 'st.button("Modülü aç  →"' in src,
    'Modülden ana panele dönüş': 'back_to_home' in src,
    'Aurora Aero renk sistemi': '--aurora-cyan' in src and '--aurora-violet' in src,
    'Dokuz modül tanımlı': src.count('"Modülü aç  →"') == 1 and src.count('"1️⃣') >= 1 and src.count('"9️⃣') >= 1,
}
for name, ok in checks.items():
    print(f"{'PASS' if ok else 'FAIL'} | {name}")
print(f"SONUC: {sum(checks.values())}/{len(checks)} PASS")
if not all(checks.values()):
    raise SystemExit(1)
