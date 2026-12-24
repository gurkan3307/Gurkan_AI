# -*- coding: utf-8 -*-
"""
GURKAN AI Guvenli Merkez
Mevcut toplama scriptlerini sirayla calistirir; arşivleme/silme yapmaz.
"""
import argparse
import importlib.util
import json
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.error import URLError, HTTPError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
LOG = ROOT / "guvenli_merkez_log.txt"
STOP = ROOT / "dur.txt"
DEFAULT_VAULT = Path(r"D:\GURKANUS27 Yapay Zeka\GURKAN_AI_Bilgi_Bankasi")
DEFAULT_MODEL = "qwen/qwen3-8b"

STAGES = [
    ("url_topla.py", []),
    ("kaynak_cek.py", []),
    ("not_uret.py", ["--model"]),  # model degeri calisma aninda eklenir
    ("bilgi_aktar.py", ["uretilen_notlar"]),  # vault ve --apply calisma aninda eklenir
]

def log_line(text):
    print(text, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(text + "\n")
        f.flush()

def parse_count(pattern, output, default=0):
    m = re.search(pattern, output, flags=re.I | re.M)
    return int(m.group(1)) if m else default

def check_model(model):
    url = "http://127.0.0.1:1234/v1/models"
    try:
        with urlopen(url, timeout=5) as response:
            data = json.loads(response.read().decode("utf-8", "replace"))
        ids = [str(item.get("id", "")) for item in data.get("data", []) if isinstance(item, dict)]
        if not ids:
            return False, "LM Studio API acik ama model listesi bos. LM Studio'da modeli yukle."
        if model not in ids:
            return False, "Istenen model listede yok: " + model + "\nGorunen modeller: " + ", ".join(ids)
        return True, "LM Studio modeli hazir: " + model
    except (URLError, HTTPError, TimeoutError, OSError, ValueError) as exc:
        return False, f"LM Studio'ya ulasilamadi ({exc}). LM Studio Local Server'i 1234 portunda baslat."

def preflight(vault, model):
    required = ["url_topla.py", "kaynak_cek.py", "not_uret.py", "bilgi_aktar.py"]
    missing = [name for name in required if not (ROOT / name).is_file()]
    if missing:
        return False, "Eksik script dosyalari: " + ", ".join(missing)
    if not (ROOT / "siteler.txt").is_file():
        return False, "siteler.txt bulunamadi. Proje klasorune siteler.txt eklemeden calisma baslatilmadi."
    if not Path(vault).is_dir():
        return False, f"Obsidian vault bulunamadi: {vault}"
    for module in ("requests", "trafilatura"):
        if importlib.util.find_spec(module) is None:
            return False, f"Python paketi eksik: {module}. Kurulum tamamlanmadan calisma baslatilmadi."
    ok, message = check_model(model)
    if not ok:
        return False, message
    return True, message

def run_stage(script, args):
    cmd = [sys.executable, str(ROOT / script), *args]
    header = f"\n=== {datetime.now():%Y-%m-%d %H:%M:%S} | {' '.join(cmd)} ==="
    with LOG.open("a", encoding="utf-8") as f:
        f.write(header + "\n")
        f.flush()
    log_line(f"\n--- Basliyor: {script} ---")
    try:
        proc = subprocess.Popen(
            cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", bufsize=1
        )
    except OSError as exc:
        return 1, "", f"Script baslatilamadi: {exc}"

    collected = []
    assert proc.stdout is not None
    try:
        for line in proc.stdout:
            collected.append(line)
            print(line, end="", flush=True)
            with LOG.open("a", encoding="utf-8") as f:
                f.write(line)
                f.flush()
    except KeyboardInterrupt:
        proc.terminate()
        try:
            proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            proc.kill()
        raise
    code = proc.wait()
    output = "".join(collected)
    if code != 0:
        return code, output, f"{script} hata koduyla bitti: {code}"
    if "LM Studio sunucusuna ulasilamadi" in output:
        return 1, output, "not_uret.py LM Studio'ya ulasamadi; sonraki adimlar calistirilmadi."
    return 0, output, ""

def main():
    parser = argparse.ArgumentParser(description="GURKAN AI guvenli otomasyon merkezi")
    parser.add_argument("--tur", type=int, default=1, help="Calisma turu sayisi; 1 = guvenli test, 0 = is kalmayana kadar")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="LM Studio model ID")
    parser.add_argument("--vault", default=str(DEFAULT_VAULT), help="Obsidian vault klasoru")
    parser.add_argument("--bekle", type=float, default=5.0, help="Turlar arasinda bekleme saniyesi")
    parser.add_argument("--kontrol", action="store_true", help="Yalnizca on kontrolleri yap; veri toplama")
    args = parser.parse_args()

    if args.tur < 0:
        parser.error("--tur sifirdan kucuk olamaz")
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(f"\n\n===== GURKAN AI Guvenli Merkez | {datetime.now():%Y-%m-%d %H:%M:%S} =====\n")

    if STOP.exists():
        log_line("DURDURMA ISARETI bulundu: dur.txt. Hicbir islem baslatilmadi.")
        log_line("Baslatmak icin dur.txt dosyasini kendin sil veya yeniden adlandir.")
        return 2

    ok, message = preflight(args.vault, args.model)
    log_line(message)
    if not ok:
        log_line("On kontrol basarisiz. Veri toplama baslatilmadi.")
        return 2
    if args.kontrol:
        log_line("On kontroller tamamlandi. --kontrol nedeniyle veri toplama yapilmadi.")
        return 0

    log_line("Guvenli mod: arsivleme/silme scripti calistirilmayacak.")
    tur = 0
    while True:
        if STOP.exists():
            log_line("dur.txt bulundu; yeni tur baslatilmiyor.")
            break
        tur += 1
        log_line(f"\n========== TUR {tur} ==========")
        stats = {"url": 0, "ham": 0, "not": 0, "aktarilan_kaynakli": 0, "aktarilan_taslak": 0}
        failed = False

        steps = [
            ("url_topla.py", []),
            ("kaynak_cek.py", []),
            ("not_uret.py", ["--model", args.model, "--max-parca", "4"]),
            ("bilgi_aktar.py", ["uretilen_notlar", "--vault", str(args.vault), "--apply"]),
        ]
        for script, extra in steps:
            if STOP.exists():
                log_line("dur.txt bulundu; siradaki adim baslatilmadi.")
                failed = True
                break
            code, output, error = run_stage(script, extra)
            if error:
                log_line("DURUM: " + error)
                failed = True
                break
            if script == "url_topla.py":
                stats["url"] = parse_count(r"urls\.txt dosyasina\s+(\d+)\s+yeni URL eklendi", output)
            elif script == "kaynak_cek.py":
                stats["ham"] = parse_count(r"OZET:\s*(\d+)\s+yeni", output)
            elif script == "not_uret.py":
                stats["not"] = parse_count(r"OZET:\s*(\d+)\s+not yazildi", output)
            elif script == "bilgi_aktar.py":
                stats["aktarilan_kaynakli"] = parse_count(r"OZET:\s*(\d+)\s+yeni \(kaynakli\)", output)
                stats["aktarilan_taslak"] = parse_count(r"OZET:.*?,\s*(\d+)\s+taslak", output)

        if failed:
            log_line("Tur guvenli sekilde durdu; hata ayrintisi yukarida ve log dosyasinda.")
            return 1

        log_line(
            "TUR OZETI | yeni URL: {url} | yeni ham kaynak: {ham} | yeni not: {not} | "
            "vault'a eklenen kaynakli not: {aktarilan_kaynakli} | taslak: {aktarilan_taslak}".format(**stats)
        )
        if args.tur and tur >= args.tur:
            log_line(f"--tur {args.tur} sinirina ulasildi.")
            break
        if not any(stats.values()):
            log_line("Yeni is bulunmadi; otomasyon normal sekilde tamamlandi.")
            break
        if args.bekle > 0:
            time.sleep(args.bekle)

    log_line("Bitti. Mevcut notlar silinmedi veya arsivlenmedi.")
    log_line("Not: model hakeminin onayi bagimsiz/harici dogrulama anlamina gelmez.")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nCtrl+C algilandi. Calisma kullanici tarafindan durduruldu.", flush=True)
        raise SystemExit(130)
