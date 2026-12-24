# -*- coding: utf-8 -*-
"""GURKAN AI: Obsidian Graph klasör renklerini otomatik ayarla.
Not dosyalarına dokunmaz; yalnızca .obsidian/graph.json ayarını değiştirir.
Var olan graph.json için önce zaman damgalı yedek oluşturur.
"""
import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path

DEFAULT_VAULT = r"D:\GURKANUS27 Yapay Zeka\GURKAN_AI_Bilgi_Bankasi"
PALETTE = [
    ("Mavi", 0x4E79A7), ("Turuncu", 0xF28E2B),
    ("Kırmızı", 0xE15759), ("Turkuaz", 0x76B7B2),
    ("Yeşil", 0x59A14F), ("Sarı", 0xEDC948),
    ("Mor", 0xB07AA1), ("Pembe", 0xFF9DA7),
    ("Kahverengi", 0x9C755F), ("Gri", 0xBAB0AC),
]
IGNORED_DIRS = {".obsidian", ".git", ".trash", ".stversions"}

def main():
    parser = argparse.ArgumentParser(description="Otomatik Obsidian Graph klasör renkleri ekler.")
    parser.add_argument("--vault", default=DEFAULT_VAULT, help="Obsidian vault klasörü")
    args = parser.parse_args()
    vault = Path(args.vault).expanduser()
    if not vault.is_dir():
        raise SystemExit(f"VAULT BULUNAMADI: {vault}")
    obsidian_dir = vault / ".obsidian"
    if not obsidian_dir.is_dir():
        raise SystemExit(f".obsidian klasörü bulunamadı: {obsidian_dir}")
    graph_file = obsidian_dir / "graph.json"
    folders = sorted(
        [p.name for p in vault.iterdir() if p.is_dir() and p.name not in IGNORED_DIRS],
        key=str.casefold
    )
    if not folders:
        raise SystemExit("Vault kökünde klasör bulunamadı.")

    settings = {}
    if graph_file.exists():
        try:
            settings = json.loads(graph_file.read_text(encoding="utf-8"))
        except Exception as exc:
            raise SystemExit(f"graph.json okunamadı; dosya değiştirilmedi: {exc}")
        if not isinstance(settings, dict):
            raise SystemExit("graph.json biçimi beklenenden farklı; dosya değiştirilmedi.")
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = graph_file.with_name(f"graph.json.backup_{stamp}")
        shutil.copy2(graph_file, backup)
        print(f"Yedek oluşturuldu: {backup}")
    else:
        print("graph.json bulunamadı; yeni ayar dosyası oluşturulacak.")

    current = settings.get("colorGroups", [])
    if not isinstance(current, list):
        raise SystemExit("colorGroups liste değil; dosya değiştirilmedi.")
    existing_queries = {
        str(item.get("query", "")).strip()
        for item in current if isinstance(item, dict)
    }
    generated = []
    for i, folder in enumerate(folders):
        query = f'path:"{folder}"'
        if query in existing_queries:
            continue
        color_name, rgb = PALETTE[i % len(PALETTE)]
        generated.append({"query": query, "color": {"a": 1, "rgb": rgb}})

    settings["colorGroups"] = generated + current
    graph_file.write_text(json.dumps(settings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Vault: {vault}")
    print(f"Klasör sayısı: {len(folders)}")
    print(f"Yeni eklenen grup: {len(generated)}")
    print(f"Toplam grup: {len(settings['colorGroups'])}")
    for i, folder in enumerate(folders):
        print(f"  - {folder} [{PALETTE[i % len(PALETTE)][0]}]")
    print("\nTamamlandı. Obsidian Graph görünümünü kapatıp yeniden aç.")
    print("Markdown notları değiştirilmedi; yalnızca graph.json güncellendi.")

if __name__ == "__main__":
    main()
