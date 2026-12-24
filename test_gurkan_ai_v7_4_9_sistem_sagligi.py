from pathlib import Path
import ast
import py_compile

APP = Path(__file__).with_name('gurkan_ai_hub_v7_4_9_SISTEM_SAGLIGI.py')
checks = []

def check(name, condition, detail=''):
    checks.append((name, bool(condition), detail))

check('Uygulama dosyası', APP.exists(), str(APP))
if APP.exists():
    source = APP.read_text(encoding='utf-8')
    try:
        py_compile.compile(str(APP), doraise=True)
        syntax_ok = True
    except Exception as exc:
        syntax_ok = False
        syntax_error = str(exc)
    check('Python sözdizimi', syntax_ok, '' if syntax_ok else syntax_error)
    try:
        tree = ast.parse(source)
        ast_ok = True
    except SyntaxError as exc:
        tree, ast_ok = None, False
    check('AST ayrıştırma', ast_ok)
    check('Merkezi sürüm v7.4.9', 'APP_VERSION = "v7.4.9"' in source)
    check('LM Studio sağlık fonksiyonu', 'def lm_studio_durumunu_kontrol_et' in source)
    check('Gerçek /v1/models uç noktası', 'http://127.0.0.1:1234/v1/models' in source)
    check('Kısa zaman aşımı', 'timeout=timeout' in source and 'timeout: float = 1.5' in source)
    check('Panelde canlı servis durumu', 'lm_durum = lm_studio_durumunu_kontrol_et()' in source)
    check('RAG meta dosyası kontrolü', 'rag_meta.exists()' in source)
    check('Dokuz modül navigasyonu korunmuş', all(x in source for x in ['B2B Müşteri Analizi', 'Medya & YouTube', 'Bilgi Bankası & RAG', 'E-Ticaret Katalog', 'Resmî Gazete', 'WhatsApp', 'Sözleşme & Fatura', 'Stok & Azalan', 'Sosyal Medya']))

print('GURKAN AI v7.4.9 - SISTEM SAGLIGI TEST RAPORU')
print('-' * 72)
for name, ok, detail in checks:
    print(f"{'PASS' if ok else 'FAIL'} | {name}" + (f" | {detail}" if detail else ''))
passed = sum(ok for _, ok, _ in checks)
failed = len(checks) - passed
print('-' * 72)
print(f'SONUC: {passed} PASS / {failed} FAIL / {len(checks)} TEST')
raise SystemExit(1 if failed else 0)
