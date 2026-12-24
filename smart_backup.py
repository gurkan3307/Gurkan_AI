#!/usr/bin/env python3
"""GURKAN AI Smart Backup Engine v7.5.9
File-level incremental snapshots with SHA-256 blob deduplication.
SQLite databases are snapshotted through SQLite Online Backup API.
"""
from __future__ import annotations
import argparse, hashlib, json, os, shutil, sqlite3, sys, time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "gurkan_ai_backup_config.json"
DEFAULT_CONFIG = {
    "backup_dir": "GURKAN_AI_BACKUPS",
    "include": [
        "*.py", "*.bat", "*.json", "*.toml", "*.yaml", "*.yml", "*.ini",
        "*.txt", "*.md", "gurkan_ai_data/*.db", "jarvis_vectors.db"
    ],
    "exclude_dirs": [
        "GURKAN_AI_BACKUPS", "backups", "__pycache__", ".git", ".venv",
        "venv", "node_modules", ".streamlit/cache", "logs", "temp", "tmp"
    ],
    "exclude_files": ["*.log", "*.tmp", "*.pyc", "*.part"],
    "optional_paths": [],
    "verify_after_snapshot": True,
    "keep_last_snapshots": 30
}

def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def load_config():
    if not CONFIG_PATH.exists():
        CONFIG_PATH.write_text(json.dumps(DEFAULT_CONFIG, ensure_ascii=False, indent=2), encoding="utf-8")
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    for k, v in DEFAULT_CONFIG.items():
        cfg.setdefault(k, v)
    return cfg

def inside(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False

def matches_any(rel: str, patterns):
    from fnmatch import fnmatch
    name = Path(rel).name
    return any(fnmatch(rel, p) or fnmatch(name, p) for p in patterns)

def discover(root: Path, cfg):
    from fnmatch import fnmatch
    excluded = set(cfg["exclude_dirs"])
    candidates = []
    for base in [root] + [Path(p).expanduser() for p in cfg.get("optional_paths", []) if p]:
        if not base.exists():
            print(f"[ATLANDI] Yol bulunamadı: {base}")
            continue
        for current, dirs, files in os.walk(base):
            cur = Path(current)
            dirs[:] = [d for d in dirs if d not in excluded and not any(
                (cur / d).as_posix().endswith("/" + x.strip("/")) for x in excluded
            )]
            for name in files:
                p = cur / name
                if inside(p, root / cfg["backup_dir"]):
                    continue
                try:
                    rel = p.relative_to(root).as_posix() if inside(p, root) else (
                        "EXTERNAL/" + hashlib.sha1(str(p.resolve()).encode()).hexdigest()[:10] + "/" + p.name
                    )
                    if matches_any(rel, cfg["exclude_files"]):
                        continue
                    if matches_any(rel, cfg["include"]):
                        st = p.stat()
                        candidates.append((p, rel, st.st_size, st.st_mtime_ns))
                except (OSError, ValueError):
                    continue
    # Deduplicate paths and sort for deterministic manifests.
    return sorted({str(p.resolve()): (p, rel, size, mt) for p, rel, size, mt in candidates}.values(),
                  key=lambda x: x[1].lower())

def sqlite_copy(source: Path, destination: Path):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(str(source), timeout=30) as src:
        with sqlite3.connect(str(destination), timeout=30) as dst:
            src.backup(dst, pages=256)

def main():
    ap = argparse.ArgumentParser(description="GURKAN AI artımlı ve doğrulamalı yedekleme")
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--config", default=str(CONFIG_PATH))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    root = Path(args.root).resolve()
    cfg_path = Path(args.config).resolve()
    cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else load_config()
    backup = Path(cfg["backup_dir"])
    backup = (root / backup).resolve() if not backup.is_absolute() else backup
    blobs = backup / "blobs"
    snapshots = backup / "snapshots"
    state_file = backup / "state.json"
    if args.dry_run:
        files = discover(root, cfg)
        print(f"ÖN İZLEME: {len(files)} dosya tarandı; hiçbir dosya değiştirilmedi.")
        for _, rel, size, _ in files[:30]:
            print(f"  {rel} ({size:,} bayt)")
        if len(files) > 30: print(f"  ... ve {len(files)-30} dosya daha")
        return 0

    backup.mkdir(parents=True, exist_ok=True)
    blobs.mkdir(exist_ok=True); snapshots.mkdir(exist_ok=True)
    old = {}
    if state_file.exists():
        try: old = json.loads(state_file.read_text(encoding="utf-8"))
        except Exception: old = {}
    previous = old.get("files", {})
    files = discover(root, cfg)
    records, changed, unchanged, errors = {}, 0, 0, []
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    stage = snapshots / (".stage_" + stamp)
    stage.mkdir()
    started = time.time()
    try:
        for path, rel, size, mtime_ns in files:
            old_rec = previous.get(rel, {})
            # Fast metadata gate: unchanged size+mtime avoids reading large files.
            if old_rec.get("size") == size and old_rec.get("mtime_ns") == mtime_ns:
                records[rel] = old_rec
                unchanged += 1
                continue
            try:
                digest = sha256_file(path)
                blob = blobs / digest[:2] / digest
                if not blob.exists():
                    blob.parent.mkdir(parents=True, exist_ok=True)
                    temp = blob.with_suffix(".tmp")
                    shutil.copy2(path, temp)
                    if sha256_file(temp) != digest:
                        temp.unlink(missing_ok=True)
                        raise IOError("Kopya SHA-256 doğrulaması başarısız")
                    os.replace(temp, blob)
                records[rel] = {"sha256": digest, "size": size, "mtime_ns": mtime_ns}
                changed += 1
                print(f"[YEDEKLENDİ] {rel}")
            except Exception as exc:
                errors.append({"file": rel, "error": str(exc)})
                print(f"[HATA] {rel}: {exc}")

        # SQLite: use consistent online snapshots. Only retain a new blob if content changed.
        db_sources = [
            (root / "gurkan_ai_data" / "gurkan_ai_state.db", "gurkan_ai_data/gurkan_ai_state.db"),
            (root / "jarvis_vectors.db", "jarvis_vectors.db")
        ]
        for db, rel in db_sources:
            if not db.is_file(): continue
            try:
                tmp = stage / (db.name + ".sqlite_snapshot")
                sqlite_copy(db, tmp)
                digest = sha256_file(tmp)
                blob = blobs / digest[:2] / digest
                if not blob.exists():
                    blob.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(tmp, blob)
                else: tmp.unlink(missing_ok=True)
                st = db.stat()
                records[rel] = {"sha256": digest, "size": blob.stat().st_size,
                                "mtime_ns": st.st_mtime_ns, "kind": "sqlite_snapshot"}
            except Exception as exc:
                errors.append({"file": rel, "error": str(exc)})
                print(f"[HATA][SQLite] {rel}: {exc}")

        snap = {
            "snapshot_id": stamp, "created_at": datetime.now().isoformat(timespec="seconds"),
            "root": str(root), "file_count": len(records), "changed_files": changed,
            "unchanged_files": unchanged, "errors": errors,
            "storage": "SHA-256 içerik adresli blob deposu; aynı içerik ikinci kez saklanmaz.",
            "files": records
        }
        manifest = stage / "manifest.json"
        manifest.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
        if cfg.get("verify_after_snapshot", True):
            for rel, rec in records.items():
                blob = blobs / rec["sha256"][:2] / rec["sha256"]
                if not blob.is_file() or sha256_file(blob) != rec["sha256"]:
                    raise IOError(f"Yedek doğrulaması başarısız: {rel}")
        final = snapshots / stamp
        os.replace(stage, final)
        state_tmp = state_file.with_suffix(".tmp")
        state_tmp.write_text(json.dumps({"files": records, "last_snapshot": stamp},
                                        ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(state_tmp, state_file)

        # Retention removes old manifests only; blobs are deliberately not garbage-collected automatically.
        keep = max(1, int(cfg.get("keep_last_snapshots", 30)))
        all_snaps = sorted([p for p in snapshots.iterdir() if p.is_dir() and not p.name.startswith(".stage_")])
        for stale in all_snaps[:-keep]:
            shutil.rmtree(stale, ignore_errors=True)
        print("\n=== GURKAN AI SMART BACKUP RAPORU ===")
        print(f"Dosya kaydı: {len(records)} | Yeni/değişen: {changed} | Değişmeyen: {unchanged}")
        print(f"Hata: {len(errors)} | Süre: {time.time()-started:.1f} sn")
        print(f"Snapshot: {final}")
        print("Not: Eski blob'lar otomatik silinmez; yanlışlıkla veri kaybı önlenir.")
        return 1 if errors else 0
    except Exception:
        shutil.rmtree(stage, ignore_errors=True)
        raise

if __name__ == "__main__":
    try: sys.exit(main())
    except Exception as exc:
        print(f"YEDEKLEME KRİTİK HATASI: {exc}")
        sys.exit(2)
