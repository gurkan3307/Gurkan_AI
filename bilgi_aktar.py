"""GURKAN AI genel bilgi aktarici: klasor veya ZIP'ten .md notlari vault'a alir.
Varsayilan: onizleme. Asla uzerine yazmaz. Kaynaksiz notlar taslak klasorune gider."""
import argparse
import hashlib
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

DEFAULT_VAULT = Path(r'D:\GURKANUS27 Yapay Zeka\GURKAN_AI_Bilgi_Bankasi')
KAYNAKLI = '10 - Kaynak Kontrollu Bilgiler'
TASLAK = '00 - Taslak Kaynaksiz'
MAX_BYTES = 200_000


def kaynaklari_oku(src):
    """(ad, icerik_bytes, hata) uretir."""
    src = Path(src)
    if src.is_dir():
        for p in sorted(src.rglob('*.md')):
            if p.name.startswith('.'):
                continue
            yield p.name, p.read_bytes(), None
    elif src.suffix.lower() == '.zip':
        with ZipFile(src) as z:
            for it in z.infolist():
                if it.is_dir():
                    continue
                yol = PurePosixPath(it.filename.replace('\\', '/'))
                if yol.suffix.lower() != '.md' or yol.name.startswith('.'):
                    continue
                if '..' in yol.parts or yol.is_absolute():
                    yield it.filename, b'', 'tehlikeli yol'
                    continue
                yield yol.name, z.read(it), None
    else:
        raise ValueError('Kaynak bir klasor ya da .zip olmali')


def kaynak_var(metin):
    satirlar = metin.lstrip('\ufeff').splitlines()
    if not satirlar or satirlar[0].strip() != '---':
        return False
    anahtar = ''
    for s in satirlar[1:]:
        if s.strip() == '---':
            break
        if s and not s[0].isspace() and not s.startswith('-'):
            anahtar = s.split(':')[0].strip()
        if anahtar in ('kaynak_url', 'kaynaklar') and 'http' in s:
            return True
    return False


def mevcut_hashler(klasorler):
    h = set()
    for k in klasorler:
        if k.is_dir():
            for p in k.glob('*.md'):
                h.add(hashlib.sha256(p.read_bytes()).hexdigest())
    return h


def aktar(kaynak, vault, uygula):
    vault = Path(vault).resolve()
    if not vault.is_dir():
        raise ValueError(f'Vault bulunamadi: {vault}')
    hedefler = {'yeni': vault / KAYNAKLI, 'taslak': vault / TASLAK}
    hashler = mevcut_hashler(hedefler.values())
    say = {'yeni': 0, 'taslak': 0, 'atlandi': 0, 'hatali': 0}

    for ad, veri, hata in kaynaklari_oku(kaynak):
        if hata or len(veri) > MAX_BYTES or not veri.strip():
            say['hatali'] += 1
            print(f'[HATALI]  {ad} ({hata or "bos/cok buyuk"})')
            continue
        h = hashlib.sha256(veri).hexdigest()
        metin = veri.decode('utf-8', errors='replace')
        tur = 'yeni' if kaynak_var(metin) else 'taslak'
        hedef = hedefler[tur] / ad
        if h in hashler or hedef.exists() or any((d / ad).exists() for d in hedefler.values()):
            say['atlandi'] += 1
            print(f'[ATLANDI] {ad} (mukerrer)')
            continue
        print(f'[{tur.upper():8}] {ad}')
        if uygula:
            hedef.parent.mkdir(parents=True, exist_ok=True)
            try:
                with hedef.open('xb') as f:
                    f.write(veri)
            except FileExistsError:
                say['atlandi'] += 1
                continue
        hashler.add(h)
        say[tur] += 1

    print(f"\nOZET: {say['yeni']} yeni (kaynakli), {say['taslak']} taslak (kaynaksiz), "
          f"{say['atlandi']} atlandi, {say['hatali']} hatali")
    print('Yazildi.' if uygula else 'ONIZLEME: hicbir sey yazilmadi. Gercek aktarim icin --apply ekle.')


def main():
    a = argparse.ArgumentParser()
    a.add_argument('kaynak', help='.md notlarin klasoru veya ZIP dosyasi')
    a.add_argument('--vault', default=str(DEFAULT_VAULT))
    a.add_argument('--apply', action='store_true')
    args = a.parse_args()
    aktar(args.kaynak, args.vault, args.apply)


if __name__ == '__main__':
    main()