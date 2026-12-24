"""GURKAN AI dongu: URL topla -> indir -> not uret -> vault'a al, tekrarla.
Durdurmak icin: Ctrl+C ya da klasorde dur.txt olustur."""
import argparse
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

KLASOR = Path(__file__).resolve().parent
DUR = KLASOR / 'dur.txt'
LOG = KLASOR / 'dongu_log.txt'
MODEL = 'qwen/qwen3-8b'


def calistir(*arg):
    env = {**os.environ, 'PYTHONIOENCODING': 'utf-8'}
    s = subprocess.run([sys.executable, *arg], cwd=KLASOR, capture_output=True,
                       text=True, encoding='utf-8', errors='replace', env=env)
    cikti = s.stdout + s.stderr
    with LOG.open('a', encoding='utf-8') as f:
        f.write(f'\n=== {datetime.now():%Y-%m-%d %H:%M:%S} {" ".join(arg)} ===\n{cikti}')
    return cikti


def ozet(cikti):
    satirlar = [x.strip() for x in cikti.splitlines() if x.strip()]
    o = [x for x in satirlar if x.startswith('OZET')]
    return o[-1] if o else (satirlar[-1] if satirlar else '(cikti yok)')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tur', type=int, default=0, help='kac tur (0 = bitene kadar)')
    args = ap.parse_args()
    DUR.unlink(missing_ok=True)
    tur = 0
    while not DUR.exists():
        tur += 1
        print(f'\n[{datetime.now():%H:%M}] TUR {tur}')
        c1 = calistir('url_topla.py')
        m = re.search(r'(\d+) yeni URL eklendi', c1)
        yeni = int(m.group(1)) if m else 0
        print('  url_topla :', ozet(c1))
        print('  kaynak_cek:', ozet(calistir('kaynak_cek.py')))
        print('  not_uret  :', ozet(calistir('not_uret.py', '--model', MODEL, '--paralel', '2', '--max-parca', '2')))
        print('  aktar     :', ozet(calistir('bilgi_aktar.py', 'uretilen_notlar', '--apply')))
        if yeni == 0:
            print('\nYeni URL kalmadi, dongu bitti.')
            break
        if args.tur and tur >= args.tur:
            break
        time.sleep(5)
    if DUR.exists():
        print('\ndur.txt bulundu, durduruldu.')


if __name__ == '__main__':
    main()
