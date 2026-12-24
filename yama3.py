from pathlib import Path

p = Path('not_uret.py')
s = p.read_text(encoding='utf-8')

YENI = r'''def hakem(model, ciftler):
    onayli = []
    debug = os.environ.get('HAKEM_DEBUG') == '1'
    for i in range(0, len(ciftler), 6):
        grup = ciftler[i:i + 6]
        liste = '\n'.join(f"{n}. IDDIA: {c['iddia']}\n   ALINTI: {c['alinti']}"
                          for n, c in enumerate(grup, 1))
        istek = (
            "/no_think\n"
            "Asagida Turkce IDDIA'lar ve her birinin Ingilizce ALINTI'si var. "
            "Her madde icin karar ver: IDDIA, ALINTI'nin anlattigi seyi dogru ozetliyor mu?\n"
            "- true: iddianin ana fikri alintida var. Ceviri ve ozet farki sorun degil.\n"
            "- false: iddia alintida OLMAYAN yeni bir bilgi, sayi, mekanizma ya da sonuc ekliyor "
            "veya alintiyla celisiyor.\n"
            'Sadece JSON dondur: {"sonuc":[{"no":1,"destekliyor":true,"neden":"kisa"}]}\n\n' + liste
        )
        try:
            sonuc = json_al(sohbet(model, istek, 800)).get('sonuc')
        except Exception as e:
            print(f'   hakem hatasi: {e}')
            continue
        if not isinstance(sonuc, list):
            print('   hakem cevabi okunamadi')
            continue
        evet = set()
        for x in sonuc:
            if not isinstance(x, dict):
                continue
            try:
                no = int(x.get('no'))
            except (TypeError, ValueError):
                continue
            if not 1 <= no <= len(grup):
                continue
            ok = str(x.get('destekliyor')).strip().lower() == 'true'
            if debug:
                print(f"   [{'EVET ' if ok else 'HAYIR'}] {grup[no - 1]['iddia'][:75]} | {str(x.get('neden', ''))[:70]}")
            if ok:
                evet.add(no)
        onayli += [c for n, c in enumerate(grup, 1) if n in evet]
    return onayli
'''

a = s.find('def hakem(model, ciftler):')
b = s.find('def dosya_adi(')
if 'HAKEM_DEBUG' in s:
    print('Zaten yamali.')
elif a < 0 or b < a:
    print('hakem fonksiyonu bulunamadi, dosyaya dokunulmadi.')
else:
    s = s[:a] + YENI + '\n\n' + s[b:]
    if '\nimport os\n' not in s:
        s = s.replace('import json\n', 'import json\nimport os\n', 1)
    p.write_text(s, encoding='utf-8')
    print('Yama uygulandi.')