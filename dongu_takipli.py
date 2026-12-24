"""GURKAN AI dongu: URL topla -> indir -> not uret -> vault'a al.

Bu surum asamalari, gecen sureyi ve mumkunse tahmini kalan sureyi gosterir.
Durdurmak icin Ctrl+C veya bu klasorde dur.txt olustur.
"""
import argparse
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

KLASOR = Path(__file__).resolve().parent
DUR = KLASOR / 'dur.txt'
LOG = KLASOR / 'dongu_log.txt'
SURELER = KLASOR / 'dongu_sureler.json'
MODEL = 'qwen/qwen3-8b'
ASAMALAR = [
    ('URL toplama', ['url_topla.py']),
    ('Kaynak indirme', ['kaynak_cek.py']),
    ('Not üretimi (LM Studio)', ['not_uret.py', '--model', MODEL, '--max-parca', '4']),
    ('Bilgi bankasına aktarma', ['bilgi_aktar.py', 'uretilen_notlar', '--apply']),
]


def oku_sureler():
    try:
        d = json.loads(SURELER.read_text(encoding='utf-8'))
        return d if isinstance(d, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def ortalama(d, anahtar):
    vals = d.get(anahtar, [])
    if not isinstance(vals, list):
        return None
    vals = [x for x in vals if isinstance(x, (int, float)) and x > 0]
    return sum(vals) / len(vals) if vals else None


def sure_yaz(saniye):
    saniye = max(0, int(saniye))
    saat, kalan = divmod(saniye, 3600)
    dakika, saniye = divmod(kalan, 60)
    if saat:
        return f'{saat} sa {dakika} dk {saniye} sn'
    if dakika:
        return f'{dakika} dk {saniye} sn'
    return f'{saniye} sn'


def tahmin_kalan(asama_adi, asama_gecen, istatistik, sonraki_asamalar, not_ilerleme=None):
    # Not üretiminde dosya başına ölçüm oluştuysa mevcut aşama için kaba tahmin yap.
    kalan_asama = None
    if not_ilerleme and not_ilerleme['toplam'] > 0 and not_ilerleme['tamamlanan'] > 0:
        kalan_dosya = max(0, not_ilerleme['toplam'] - not_ilerleme['tamamlanan'])
        dosya_basi = asama_gecen / not_ilerleme['tamamlanan']
        kalan_asama = kalan_dosya * dosya_basi
    else:
        ort = ortalama(istatistik, asama_adi)
        if ort is not None:
            kalan_asama = max(0, ort - asama_gecen)

    kalan_sonraki = []
    for ad in sonraki_asamalar:
        ort = ortalama(istatistik, ad)
        if ort is None:
            return (kalan_asama, None)
        kalan_sonraki.append(ort)
    if kalan_asama is None:
        return (None, None)
    return (kalan_asama, kalan_asama + sum(kalan_sonraki))


def calistir(asama_adi, *arg, tum_baslangic, istatistik, sonraki_asamalar, not_ilerleme=None):
    env = {**os.environ, 'PYTHONIOENCODING': 'utf-8', 'PYTHONUNBUFFERED': '1'}
    baslangic = time.monotonic()
    q = queue.Queue()
    satirlar = []
    sayac = {'tamamlanan': 0}
    toplam_not = not_ilerleme['toplam'] if not_ilerleme else 0

    p = subprocess.Popen(
        [sys.executable, *arg], cwd=KLASOR, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace',
        bufsize=1, env=env
    )

    def oku_cikti():
        try:
            for line in p.stdout:
                q.put(line)
        finally:
            q.put(None)

    t = threading.Thread(target=oku_cikti, daemon=True)
    t.start()
    son_heartbeat = 0
    bitti_okuma = False
    while not (p.poll() is not None and bitti_okuma):
        try:
            item = q.get(timeout=0.5)
            if item is None:
                bitti_okuma = True
            else:
                satirlar.append(item)
                if not_ilerleme and re.match(r'^\[(NOT|YETERSIZ|ATLANDI)\]', item.strip()):
                    sayac['tamamlanan'] += 1
        except queue.Empty:
            pass

        gecen = time.monotonic() - baslangic
        if gecen - son_heartbeat >= 10:
            son_heartbeat = gecen
            toplam_gecen = time.monotonic() - tum_baslangic
            kalan_asama, kalan_tur = tahmin_kalan(
                asama_adi, gecen, istatistik, sonraki_asamalar,
                ({'tamamlanan': sayac['tamamlanan'], 'toplam': toplam_not} if not_ilerleme else None)
            )
            msg = f'\r  [{asama_adi}] Aşama: {sure_yaz(gecen)} | Toplam: {sure_yaz(toplam_gecen)}'
            if not_ilerleme and toplam_not:
                msg += f' | Not dosyası: {sayac["tamamlanan"]}/{toplam_not} (yaklaşık)'
            if kalan_tur is not None:
                msg += f' | Turda kalan tahmini: {sure_yaz(kalan_tur)}'
            elif kalan_asama is not None:
                msg += f' | Bu aşamada kalan tahmini: {sure_yaz(kalan_asama)}'
            else:
                msg += ' | Kalan süre: ölçüm birikiyor'
            print(msg + ' ' * 4, end='', flush=True)

    sure = time.monotonic() - baslangic
    print(' ' * 150 + '\r', end='', flush=True)
    cikti = ''.join(satirlar)
    with LOG.open('a', encoding='utf-8') as f:
        f.write(f'\n=== {datetime.now():%Y-%m-%d %H:%M:%S} {asama_adi}: {" ".join(arg)} ===\n{cikti}')
    istatistik.setdefault(asama_adi, []).append(round(sure, 2))
    istatistik[asama_adi] = istatistik[asama_adi][-5:]
    SURELER.write_text(json.dumps(istatistik, ensure_ascii=False, indent=2), encoding='utf-8')
    return cikti, sure, p.returncode


def ozet(cikti):
    satirlar = [x.strip() for x in cikti.splitlines() if x.strip()]
    o = [x for x in satirlar if x.startswith('OZET')]
    return o[-1] if o else (satirlar[-1] if satirlar else '(çıktı yok)')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tur', type=int, default=0, help='kaç tur (0 = bitene kadar)')
    args = ap.parse_args()
    DUR.unlink(missing_ok=True)
    istatistik = oku_sureler()
    tur = 0
    tum_baslangic = time.monotonic()

    while not DUR.exists():
        tur += 1
        tur_baslangic = time.monotonic()
        print(f'\n[{datetime.now():%H:%M:%S}] TUR {tur} başladı')
        yeni_url_sayisi = None

        for i, (ad, komut) in enumerate(ASAMALAR):
            kalan_adlar = [x[0] for x in ASAMALAR[i + 1:]]
            ham = KLASOR / 'ham_kaynaklar'
            toplam_json = len(list(ham.glob('*.json'))) if ham.is_dir() else 0
            not_ilerleme = {'toplam': toplam_json} if ad.startswith('Not üretimi') else None
            print(f'  > {ad} başladı. 10 saniyede bir durum güncellenecek.', flush=True)
            cikti, sure, kod = calistir(
                ad, *komut, tum_baslangic=tum_baslangic,
                istatistik=istatistik, sonraki_asamalar=kalan_adlar,
                not_ilerleme=not_ilerleme
            )
            print(f'  ✓ {ad}: {ozet(cikti)} | Süre: {sure_yaz(sure)}')
            if ad == 'URL toplama':
                m = re.search(r'(\d+) yeni URL eklendi', cikti)
                yeni_url_sayisi = int(m.group(1)) if m else None
            if kod != 0:
                print(f'  UYARI: {ad} aşaması çıkış kodu {kod} ile bitti. Log: {LOG.name}')
                print('  Güvenlik için bu tur durduruldu; sonraki aşamalar çalıştırılmadı.')
                return

        tur_suresi = time.monotonic() - tur_baslangic
        print(f'\nTUR {tur} tamamlandı. Tur süresi: {sure_yaz(tur_suresi)}')
        if yeni_url_sayisi == 0:
            print('Yeni URL kalmadı; döngü tamamlandı.')
            break
        if args.tur and tur >= args.tur:
            break
        if DUR.exists():
            break
        time.sleep(5)

    if DUR.exists():
        print('\ndur.txt bulundu, döngü durduruldu.')
    print(f'Toplam geçen süre: {sure_yaz(time.monotonic() - tum_baslangic)}')
    print(f'Süre ölçümleri kaydedildi: {SURELER.name}')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nKullanıcı tarafından durduruldu (Ctrl+C).')
