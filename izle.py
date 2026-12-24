"""Indirme ilerlemesi. Calistir: python izle.py  (Ctrl+C ile cik)"""
import os
import time
from pathlib import Path

K = Path(__file__).resolve().parent
HAM = K / 'ham_kaynaklar'
URLS = K / 'urls.txt'

while True:
    if URLS.is_file():
        toplam = len({s.strip() for s in URLS.read_text(encoding='utf-8').splitlines()
                      if s.strip().startswith('http')})
    else:
        toplam = 0
    dosyalar = list(HAM.glob('*.json')) if HAM.is_dir() else []
    kisa = len(list(HAM.glob('*.kisa'))) if HAM.is_dir() else 0
    simdi = time.time()
    hiz = sum(1 for f in dosyalar if simdi - f.stat().st_mtime < 300) / 5
    kalan = max(toplam - len(dosyalar) - kisa, 0)

    os.system('cls')
    print(f'urls.txt toplam URL : {toplam}')
    print(f'Indirilen sayfa     : {len(dosyalar)}')
    print(f'Kalan (yaklasik)    : {kalan}')
    if hiz > 0:
        print(f'Hiz (son 5 dk)      : {hiz:.1f} sayfa/dk')
        print(f'Tahmini kalan sure  : ~{kalan / hiz:.0f} dk (~{kalan / hiz / 60:.1f} saat)')
    else:
        print('Hiz                 : son 5 dakikada yeni sayfa yok (bitmis ya da takilmis)')
    print('\n15 sn sonra yenilenir. Cikis: Ctrl+C')
    time.sleep(15)