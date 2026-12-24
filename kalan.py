from pathlib import Path

k = Path(__file__).resolve().parent
ham = len(list((k / 'ham_kaynaklar').glob('*.json')))
isaret = len(list((k / 'ham_kaynaklar').glob('*.islendi')))
notlar = len(list((k / 'uretilen_notlar').glob('*.md')))
kalan = max(ham - isaret - notlar, 0)
print(f'Indirilen sayfa : {ham}')
print(f'Not yazilan     : {notlar}')
print(f'Yetersiz isaret : {isaret}')
print(f'Kalan sayfa     : ~{kalan}')
print(f'Kalan sure      : ~{kalan * 31 / 3600:.1f} saat (sayfa basi 31 sn varsayimiyla)')