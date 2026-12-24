# GURKAN AI - 10 saniyelik indirme takip ekranı
# Bu dosya kalan.py dosyasını çalıştırıp sonuçları gösterir.
# Mevcut indirme dosyalarını veya notları değiştirmez.

import os
import re
import subprocess
import sys
import time
from collections import deque
from datetime import datetime

INTERVAL_SECONDS = 10
history = deque()
previous_count = None
previous_time = None
started_at = time.monotonic()

def read_status():
    result = subprocess.run(
        [sys.executable, "kalan.py"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    output = (result.stdout or "").strip()
    if result.stderr:
        output += "\n" + result.stderr.strip()
    match = re.search(r"İndirilen\s+sayfa\s*:\s*(\d+)", output, re.IGNORECASE)
    count = int(match.group(1)) if match else None
    return output, count, result.returncode

def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")

print("GURKAN AI takip ekranı başlıyor. Durdurmak için Ctrl+C.")
time.sleep(1)

try:
    while True:
        cycle_started = time.monotonic()
        output, count, return_code = read_status()
        sample_time = time.monotonic()

        if count is not None:
            history.append((sample_time, count))
            while history and sample_time - history[0][0] > 120:
                history.popleft()

        clear_screen()
        print("GURKAN AI — İNDİRME TAKİBİ")
        print(f"Güncelleme aralığı: {INTERVAL_SECONDS} saniye")
        print(f"Saat: {datetime.now().strftime('%H:%M:%S')}")
        print("-" * 54)
        print(output if output else "kalan.py çıktı üretmedi.")
        print("-" * 54)

        if count is not None:
            if previous_count is not None and previous_time is not None:
                elapsed = sample_time - previous_time
                delta = count - previous_count
                if elapsed > 0 and delta >= 0:
                    print(f"Son ölçüm aralığı hızı : {delta * 60 / elapsed:.1f} sayfa/dk")
                elif delta < 0:
                    print("Hız: Sayaç azalmış; önceki ölçümle karşılaştırılamadı.")

            minute_sample = None
            for sample in history:
                if sample_time - sample[0] >= 55:
                    minute_sample = sample
            if minute_sample is not None:
                elapsed_minute = sample_time - minute_sample[0]
                delta_minute = count - minute_sample[1]
                if elapsed_minute > 0 and delta_minute >= 0:
                    print(f"Son ~1 dakika ortalaması: {delta_minute * 60 / elapsed_minute:.1f} sayfa/dk")
            else:
                print("Son 1 dakika ortalaması: hesaplanıyor (en az 1 dakika bekle).")
            previous_count = count
            previous_time = sample_time
        else:
            print("Sayfa sayısı okunamadı. kalan.py çıktısındaki 'İndirilen sayfa' satırını kontrol et.")

        elapsed_total = int(time.monotonic() - started_at)
        print(f"Takip süresi: {elapsed_total // 3600:02d}:{(elapsed_total % 3600) // 60:02d}:{elapsed_total % 60:02d}")
        print("\nBir sonraki güncelleme 10 saniye içinde. Durdurmak için Ctrl+C.")

        spent = time.monotonic() - cycle_started
        time.sleep(max(1, INTERVAL_SECONDS - spent))

except KeyboardInterrupt:
    print("\nTakip durduruldu. İndirme işlemi ayrıca çalışıyorsa bundan etkilenmez.")
