#!/usr/bin/env python3
"""GURKAN AI v7.0 isolated test runner. Place beside gurkan_ai_hub_v7_0.py.
Run: python run_tests.py
Only creates synthetic input and reports under ./test_sonuclari/<timestamp>/.
"""
import csv, importlib.util, inspect, sys, traceback
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
MODULE = BASE / "gurkan_ai_hub_v7_0.py"
OUT = BASE / "test_sonuclari" / datetime.now().strftime("%Y%m%d_%H%M%S")
OUT.mkdir(parents=True, exist_ok=False)
INPUT = OUT / "test_musteriler_sentetik.csv"
HEADERS = ["Şirket", "Bölüm", "İlgili Kişi", "Puan", "Potansiyel"]
ROWS = [
    ["Test Alfa Ltd.", "Bakım", "Test Kişi A", 9, "Yüksek"],
    ["Test Beta Ltd.", "Teknik", "Test Kişi B", 7, "Yüksek"],
    ["Test Gama Ltd.", "Satış", "Test Kişi C", 4, "Orta"],
    ["Test Delta Ltd.", "Destek", "Test Kişi D", 2, "Düşük"],
]
results = []

def result(name, status, detail):
    results.append({"test": name, "status": status, "detail": str(detail).replace("\n", " ")[:1000]})

def run(name, fn):
    try:
        result(name, "PASS", fn() or "Başarılı")
    except Exception as e:
        result(name, "FAIL", f"{type(e).__name__}: {e}")

def find_fn(mod, names):
    for n in names:
        f = getattr(mod, n, None)
        if callable(f):
            return n, f
    return None, None

def call_df_function(fn, df, extra_values=None):
    extra_values = extra_values or {}
    sig = inspect.signature(fn)
    params = list(sig.parameters.values())
    if not params:
        raise RuntimeError("Fonksiyon gerekli DataFrame parametresini almıyor.")
    kwargs, positional = {}, [df]
    for p in params[1:]:
        if p.name in extra_values:
            kwargs[p.name] = extra_values[p.name]
        elif p.default is inspect.Parameter.empty and p.kind not in (
            inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD
        ):
            raise RuntimeError(f"Eşleştirilemeyen zorunlu parametre: {p.name}; imza={sig}")
    return fn(*positional, **kwargs)

def main():
    print("GURKAN AI v7.0 — OTOMATİK TESTLER")
    print("Çıktı klasörü:", OUT)
    def csv_test():
        with INPUT.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f); w.writerow(HEADERS); w.writerows(ROWS)
        with INPUT.open(newline="", encoding="utf-8-sig") as f:
            data = list(csv.reader(f))
        assert data[0] == HEADERS, f"Sütunlar uyuşmuyor: {data[0]}"
        assert len(data) == len(ROWS) + 1, "Satır sayısı uyuşmuyor"
        return f"{len(ROWS)} sentetik kayıt ve sütunlar doğrulandı"
    run("1. CSV Dosyası", csv_test)

    mod = None
    try:
        if not MODULE.exists():
            raise FileNotFoundError(f"Modül bulunamadı: {MODULE}")
        spec = importlib.util.spec_from_file_location("gurkan_ai_hub_v7_0_test", MODULE)
        if not spec or not spec.loader: raise ImportError("Modül spec oluşturulamadı")
        mod = importlib.util.module_from_spec(spec); sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        result("2. Python Import", "PASS", "Ana modül yüklendi")
    except Exception as e:
        result("2. Python Import", "FAIL", f"{type(e).__name__}: {e}")

    df = segments = None
    if mod is None:
        for n in ["3. Veri Yükleme", "4. Segmentasyon", "5. Teklif Oluşturma",
                  "6. Rapor Oluşturma", "7. Ana İş Akışı", "8. Filtre Kontrolü"]:
            result(n, "BLOCKED", "Ana modül yüklenemedi")
    else:
        loader_name, loader = find_fn(mod, ["musteri_veri_yukle", "müşteri_veri_yükle"])
        if loader:
            def load_test():
                nonlocal df
                sig = inspect.signature(loader)
                path_args = {k: str(INPUT) for k in
                             ["csv_yolu", "dosya_yolu", "file_path", "path", "dosya", "csv_path"]
                             if k in sig.parameters}
                required = [p for p in sig.parameters.values()
                            if p.default is inspect.Parameter.empty and p.kind in
                            (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
                if not required:
                    raise RuntimeError("Yükleyici dosya yolu parametresi almıyor; gerçek dosyaya erişim riski nedeniyle çağrılmadı")
                first = required[0]
                if first.name not in path_args:
                    path_args[first.name] = str(INPUT)
                df = loader(**path_args)
                if isinstance(df, tuple) and df: df = df[0]
                if df is None or not hasattr(df, "columns"): raise AssertionError("DataFrame dönmedi")
                if len(df) != len(ROWS): raise AssertionError(f"{len(ROWS)} satır bekleniyordu, {len(df)} geldi")
                return f"{len(df)} sentetik kayıt yüklendi ({loader_name})"
            run("3. Veri Yükleme", load_test)
        else: result("3. Veri Yükleme", "BLOCKED", "musteri_veri_yukle fonksiyonu bulunamadı")

        seg_name, seg_fn = find_fn(mod, ["musteri_segmentle", "müşteri_segmentle"])
        if seg_fn and df is not None:
            def segment_test():
                nonlocal segments
                params = inspect.signature(seg_fn).parameters
                extras = {k: 5 for k in params if k.lower() in
                          ["puan_entrance", "puan_esigi", "esik", "eşik", "threshold"]}
                segments = call_df_function(seg_fn, df, extras)
                if segments is None: raise AssertionError("Segmentasyon sonucu None")
                return f"{seg_name}; sonuç türü {type(segments).__name__}"
            run("4. Segmentasyon", segment_test)
        else: result("4. Segmentasyon", "BLOCKED", "Fonksiyon yok veya veri yükleme başarısız")

        offer_name, offer_fn = find_fn(mod, ["teklif_olustur", "teklif_oluştur"])
        if offer_fn and segments is not None and df is not None:
            def offer_test():
                customer = df.iloc[0].to_dict()
                params = inspect.signature(offer_fn).parameters
                if not params: raise RuntimeError("Teklif fonksiyonu parametre almıyor")
                extras = {k: "Yazılım Danışmanlığı" for k in params if k in ["hizmet_tipi", "service_type"]}
                offer = call_df_function(offer_fn, customer, extras)
                if offer is None or offer == "": raise AssertionError("Teklif boş döndü")
                return f"{offer_name}; sentetik müşteri için çıktı üretildi"
            run("5. Teklif Oluşturma", offer_test)
        else: result("5. Teklif Oluşturma", "BLOCKED", "Segmentasyon başarısız veya teklif fonksiyonu yok")

        report_name, report_fn = find_fn(mod, ["rapor_olustur", "rapor_oluştur"])
        if report_fn and df is not None:
            def report_test():
                params = inspect.signature(report_fn).parameters
                extras = {k: "b2b_analizi" for k in params if k in ["rapor_tipi", "report_type"]}
                report = call_df_function(report_fn, df, extras)
                if report is None: raise AssertionError("Rapor None döndü")
                return f"{report_name}; çıktı türü {type(report).__name__}"
            run("6. Rapor Oluşturma", report_test)
        else: result("6. Rapor Oluşturma", "BLOCKED", "DataFrame veya rapor fonksiyonu yok")

        # Deliberately not calling the no-argument production loop: it may touch live files.
        result("7. Ana İş Akışı", "BLOCKED",
               "hub_ana_dongu() güvenli test arayüzü olmadan çağrılmadı; gerçek dosyalara yan etki riski var")

        filter_name, filter_fn = find_fn(mod, ["filtre_kontrolu", "filtrele", "musteri_filtrele",
                                               "müşteri_filtrele", "filtre_uygula"])
        if filter_fn and df is not None:
            run("8. Filtre Kontrolü", lambda: (
                f"{filter_name}; çıktı türü {type(call_df_function(filter_fn, df)).__name__}"
            ))
        else: result("8. Filtre Kontrolü", "BLOCKED", "Bilinen filtre fonksiyonu bulunamadı")

    counts = {s: sum(x["status"] == s for x in results) for s in ["PASS", "FAIL", "BLOCKED"]}
    csv_out, md_out = OUT / "test_sonuclari.csv", OUT / "test_sonuclari.md"
    with csv_out.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["test", "status", "detail"]); w.writeheader(); w.writerows(results)
    with md_out.open("w", encoding="utf-8") as f:
        f.write("# GURKAN AI v7.0 — Test Sonuçları\n\n")
        f.write(f"Tarih: {datetime.now().isoformat(timespec='seconds')}\n\n")
        f.write(f"**Toplam:** {counts['PASS']} PASS · {counts['FAIL']} FAIL · {counts['BLOCKED']} BLOCKED\n\n")
        f.write("| No | Test | Durum | Açıklama |\n|---:|---|---|---|\n")
        for i, x in enumerate(results, 1):
            f.write(f"| {i} | {x['test']} | **{x['status']}** | {x['detail'].replace('|', '\\|')} |\n")
    print("\n| No | Test | Durum | Açıklama |")
    print("|---:|---|---|---|")
    for i, x in enumerate(results, 1): print(f"| {i} | {x['test']} | {x['status']} | {x['detail'][:110]} |")
    print(f"\nTOPLAM: {counts['PASS']} PASS, {counts['FAIL']} FAIL, {counts['BLOCKED']} BLOCKED")
    print("CSV:", csv_out); print("Markdown:", md_out)
    print("BLOCKED testler başarılı sayılmamıştır.")
    return 1 if counts["FAIL"] else 2 if counts["BLOCKED"] else 0

if __name__ == "__main__":
    try: raise SystemExit(main())
    except Exception:
        traceback.print_exc()
        raise
