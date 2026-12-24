# GURKAN AI Hub v7.4.4 - Yerel test paketi
# Kullanim: python test_gurkan_ai_hub_v7_4_4.py
from __future__ import annotations
import ast
import sys
import tempfile
import traceback
from pathlib import Path
from datetime import datetime, timedelta
import json

APP_FILE = Path(__file__).with_name('gurkan_ai_hub_v7_4_4_STABILIZASYON.py')

try:
    import pandas as pd
except Exception as exc:
    print(f'BLOCKED | pandas yuklu degil: {exc}')
    sys.exit(2)

results = []
def record(name, fn):
    try:
        detail = fn()
        results.append((name, 'PASS', str(detail or 'OK')))
    except Exception as exc:
        results.append((name, 'FAIL', f'{type(exc).__name__}: {exc}'))
        traceback.print_exc()


def load_test_functions():
    if not APP_FILE.exists():
        raise FileNotFoundError(f'Uygulama dosyasi bulunamadi: {APP_FILE}')
    source = APP_FILE.read_text(encoding='utf-8')
    tree = ast.parse(source, filename=str(APP_FILE))
    wanted = {
        'musteri_veri_yukle', 'musteri_segmentle', 'teklif_olustur',
        'hesaplama_metni', 'rapor_olustur', 'raporu_yazdir', 'hub_ana_dongu'
    }
    nodes = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in wanted]
    found = {n.name for n in nodes}
    missing = wanted - found
    if missing:
        raise AssertionError('Beklenen fonksiyonlar eksik: ' + ', '.join(sorted(missing)))
    namespace = {
        'pd': pd, 'Path': Path, 'datetime': datetime, 'timedelta': timedelta,
        'json': json
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(APP_FILE), 'exec'), namespace)
    return namespace

NS = None
def setup():
    global NS
    NS = load_test_functions()
    return f'{len(NS)} isim alani hazirlandi; uygulama AST/syntax kontrolu gecti'

record('01 - Uygulama dosyasi ve fonksiyonlar', setup)

if NS is not None:
    def csv_load():
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / 'ornek_musteriler.csv'
            pd.DataFrame([
                {'Şirket':'Test AŞ', 'Bölüm':'Yazilim', 'İlgili Kişi':'Deniz', 'Puan':'9', 'Potansiyel':'9'},
                {'Şirket':'Test Ltd', 'Bölüm':'Satis', 'İlgili Kişi':'Ece', 'Puan':'6', 'Potansiyel':'5'},
            ]).to_csv(p, index=False, encoding='utf-8-sig')
            df = NS['musteri_veri_yukle'](str(p))
            assert len(df) == 2 and int(df.iloc[0]['Puan']) == 9
            return f'{len(df)} satir okundu'
    record('02 - CSV veri yukleme', csv_load)

    def segmentation():
        df = pd.DataFrame([
            {'Şirket':'A', 'Puan':9, 'Potansiyel':9},
            {'Şirket':'B', 'Puan':6, 'Potansiyel':5},
            {'Şirket':'C', 'Puan':2, 'Potansiyel':9},
        ])
        s = NS['musteri_segmentle'](df, puan_entrance=5)
        assert len(s['Yüksek']) == 1 and len(s['Orta']) == 1
        assert sum(map(len, s.values())) == 2
        return f"Yuksek={len(s['Yüksek'])}, Orta={len(s['Orta'])}, Dusuk={len(s['Düşük'])}"
    record('03 - Musteri segmentasyonu ve puan esigi', segmentation)

    def offer_name():
        offer = NS['teklif_olustur']({'Şirket':'Deneme AŞ','İlgili Kişi':'Gurkan','Puan':9,'Potansiyel':9})
        assert 'Sayın Gurkan' in offer['metin']
        assert offer.get('ili_g_kisi') == 'Gurkan'
        return 'Ilgili kisi teklif metninde dogru'
    record('04 - Teklif ve ilgili kisi alani', offer_name)

    def report_consistency():
        df = pd.DataFrame([
            {'Şirket':'A','Bölüm':'IT','Puan':9,'Potansiyel':9},
            {'Şirket':'B','Bölüm':'IT','Puan':6,'Potansiyel':5},
            {'Şirket':'C','Bölüm':'Ops','Puan':2,'Potansiyel':9},
        ])
        report = NS['rapor_olustur'](df, puan_entrance=5)
        assert report['segment_dagilimi'] == {'Yüksek':1,'Orta':1,'Düşük':0}
        return str(report['segment_dagilimi'])
    record('05 - Rapor/segment esik tutarliligi', report_consistency)

    def main_flow():
        df = pd.DataFrame([
            {'Şirket':'A','Bölüm':'IT','İlgili Kişi':'Ada','Puan':9,'Potansiyel':9},
            {'Şirket':'B','Bölüm':'Ops','İlgili Kişi':'Can','Puan':6,'Potansiyel':5},
        ])
        with tempfile.TemporaryDirectory() as td:
            result = NS['hub_ana_dongu'](output_klasoru=td, df=df, puan_entrance=5)
            assert result['toplam_musteri'] == 2
            assert result['puan_esigi'] == 5
            assert result['teklif_sayisi'] == 1
            assert Path(result['rapor_dosyasi']).exists()
            return f"{result['toplam_musteri']} musteri; {result['teklif_sayisi']} teklif; rapor olustu"
    record('06 - Uctan uca B2B is akisi', main_flow)

print('\nGURKAN AI v7.4.4 TEST RAPORU')
print('-' * 58)
for name, status, detail in results:
    print(f'{status:4} | {name} | {detail}')
passed = sum(1 for _, s, _ in results if s == 'PASS')
failed = sum(1 for _, s, _ in results if s == 'FAIL')
print('-' * 58)
print(f'SONUC: {passed} PASS / {failed} FAIL / {len(results)} TEST')
print('NOT: Bu paket B2B cekirdek fonksiyonlarini ve syntax yapisini test eder; Streamlit arayuzundeki diger modullerin canli testi degildir.')
sys.exit(1 if failed else 0)
