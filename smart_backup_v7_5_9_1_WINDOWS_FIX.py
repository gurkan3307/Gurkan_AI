#!/usr/bin/env python3
# GURKAN AI v7.5.9.1 - Windows-safe, app-focused incremental backup
from __future__ import annotations
import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "gurkan_ai_backup_config.json"

DEFAULT = {
    "backup_dir": "GURKAN_AI_BACKUPS",
    "keep_last_snapshots": 30,
    "verify_after_snapshot": True
}

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()

def read_config(path: Path):
    if path.exists():
        try:
            cfg = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise RuntimeError(f"Ayar dosyası okunamadı: {exc}")
    else:
        cfg = {}
    for key, value in DEFAULT.items():
        cfg.setdefault(key, value)
    return cfg

def collect_files(root: Path, backup: Path):
    """Only top-level application files + explicitly supported SQLite DBs.
    This intentionally avoids sweeping nested Markdown knowledge/archive folders.
    """
    found = []
    allowed_ext = {".py", ".bat", ".json", ".toml", ".yaml", ".yml", ".ini", ".txt"}
    excluded_names = {"gurkan_ai_backup_config.json"}  # config is added explicitly below
    for p in root.iterdir():
        if not p.is_file() or p.suffix.lower() not in allowed_ext:
            continue
        if p.name.lower().endswith((".log", ".tmp", ".pyc", ".part")):
            continue
        if p.name.lower() in excluded_names:
            continue
        try:
            st = p.stat()
            found.append((p, p.relative_to(root).as_posix(), st.st_size, st.st_mtime_ns))
        except OSError as exc:
            print(f"[ATLANDI] {p.name}: {exc}")

    cfg_file = root / "gurkan_ai_backup_config.json"
    if cfg_file.is_file():
        st = cfg_file.stat()
        found.append((cfg_file, cfg_file.name, st.st_size, st.st_mtime_ns))

    dbs = [
        (root / "gurkan_ai_data" / "gurkan_ai_state.db", "gurkan_ai_data/gurkan_ai_state.db"),
        (root / "jarvis_vectors.db", "jarvis_vectors.db")
    ]
    for db, rel in dbs:
        if db.is_file():
            st = db.stat()
            found.append((db, rel, st.st_size, st.st_mtime_ns))
    return sorted(found, key=lambda x: x[1].lower())

def sqlite_snapshot(source: Path, target: Path):
    target.parent.mkdir(parents=True, exist_ok=True)
    # Unique target file; connections are closed before any hash/copy/move operation.
    with sqlite3.connect(str(source), timeout=90) as src:
        with sqlite3.connect(str(target), timeout=90) as dst:
            src.backup(dst, pages=128, sleep=0.1)

def write_blob(source: Path, blob: Path, expected_hash: str):
    if blob.exists():
        if sha256(blob) == expected_hash:
            return
        # Do not overwrite a suspicious/corrupt blob in place.
        corrupt = blob.with_name(blob.name + ".corrupt_" + datetime.now().strftime("%Y%m%d%H%M%S"))
        shutil.copy2(blob, corrupt)

    blob.parent.mkdir(parents=True, exist_ok=True)
    temp = blob.with_name(blob.name + ".incoming_" + str(os.getpid()))
    last_error = None
    for attempt in range(8):
        try:
            shutil.copyfile(source, temp)
            if sha256(temp) != expected_hash:
                raise IOError("Geçici kopyanın SHA-256 değeri eşleşmedi")
            try:
                os.replace(temp, blob)
            except PermissionError:
                # Windows Defender/indexer may briefly hold the destination.
                time.sleep(1.0 + attempt * 0.5)
                if blob.exists() and sha256(blob) == expected_hash:
                    temp.unlink(missing_ok=True)
                    return
                os.replace(temp, blob)
            if sha256(blob) != expected_hash:
                raise IOError("Blob son doğrulaması başarısız")
            return
        except (PermissionError, OSError) as exc:
            last_error = exc
            time.sleep(min(1 + attempt, 5))
            temp.unlink(missing_ok=True)
    raise RuntimeError(f"Blob yazılamadı: {last_error}")

def main():
    parser = argparse.ArgumentParser(description="GURKAN AI Windows-safe incremental backup")
    parser.add_argument("--root", default=str(ROOT))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    cfg = read_config(root / "gurkan_ai_backup_config.json")
    backup = Path(cfg["backup_dir"])
    if not backup.is_absolute():
        backup = root / backup
    backup = backup.resolve()
    blobs = backup / "blobs"
    snapshots = backup / "snapshots"
    state_path = backup / "state.json"

    files = collect_files(root, backup)
    print(f"Uygulama kapsamı: {len(files)} dosya (iç içe bilgi/Markdown arşivleri hariç)")
    if args.dry_run:
        for _, rel, size, _ in files:
            print(f"  {rel} ({size:,} bayt)")
        print("KURU TEST: Hiçbir dosya değiştirilmedi.")
        return 0

    backup.mkdir(parents=True, exist_ok=True)
    blobs.mkdir(exist_ok=True)
    snapshots.mkdir(exist_ok=True)
    try:
        old_state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    except Exception:
        old_state = {}
    old_files = old_state.get("files", {})

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    # Create the final snapshot directory directly. No Windows directory rename required.
    snapshot_dir = snapshots / stamp
    snapshot_dir.mkdir(parents=True, exist_ok=False)
    records, changed, unchanged, errors = {}, 0, 0, []
    start = time.time()

    for path, rel, size, mtime_ns in files:
        old = old_files.get(rel, {})
        # Fast metadata path only for ordinary files. DBs always get a consistent SQLite snapshot.
        is_db = rel.endswith(".db")
        if not is_db and old.get("size") == size and old.get("mtime_ns") == mtime_ns:
            records[rel] = old
            unchanged += 1
            continue

        temp_source = None
        try:
            if is_db:
                fd, tmp_name = tempfile.mkstemp(prefix="gurkan_sqlite_", suffix=".db", dir=str(snapshot_dir))
                os.close(fd)
                temp_source = Path(tmp_name)
                sqlite_snapshot(path, temp_source)
                source_for_hash = temp_source
            else:
                source_for_hash = path

            digest = sha256(source_for_hash)
            blob = blobs / digest[:2] / digest
            if not blob.exists() or sha256(blob) != digest:
                write_blob(source_for_hash, blob, digest)

            records[rel] = {
                "sha256": digest,
                "size": blob.stat().st_size,
                "mtime_ns": mtime_ns,
                **({"kind": "sqlite_snapshot"} if is_db else {})
            }
            changed += 1
            print(f"[YEDEKLENDİ] {rel}")
        except Exception as exc:
            errors.append({"file": rel, "error": str(exc)})
            print(f"[HATA] {rel}: {exc}")
        finally:
            if temp_source:
                temp_source.unlink(missing_ok=True)

    manifest_data = {
        "snapshot_id": stamp,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "root": str(root),
        "file_count": len(records),
        "changed_files": changed,
        "unchanged_files": unchanged,
        "errors": errors,
        "scope": "Yalnızca uygulama kök dosyaları ve belirlenen SQLite veritabanları; alt klasörlerdeki bilgi bankası arşivleri hariç.",
        "files": records
    }
    manifest_path = snapshot_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest_data, ensure_ascii=False, indent=2), encoding="utf-8")

    if cfg.get("verify_after_snapshot", True):
        for rel, rec in records.items():
            blob = blobs / rec["sha256"][:2] / rec["sha256"]
            if not blob.is_file() or sha256(blob) != rec["sha256"]:
                errors.append({"file": rel, "error": "Blob doğrulaması başarısız"})
        if errors:
            manifest_data["errors"] = errors
            manifest_path.write_text(json.dumps(manifest_data, ensure_ascii=False, indent=2), encoding="utf-8")

    # Commit state only after manifest is written and blob verification is complete.
    if not errors:
        state_tmp = state_path.with_name("state.json.tmp")
        state_tmp.write_text(json.dumps({"files": records, "last_snapshot": stamp},
                                        ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(state_tmp, state_path)

        keep = max(1, int(cfg.get("keep_last_snapshots", 30)))
        all_snaps = sorted(p for p in snapshots.iterdir()
                           if p.is_dir() and not p.name.startswith("."))
        for stale in all_snaps[:-keep]:
            shutil.rmtree(stale, ignore_errors=True)

    print("\n=== GURKAN AI v7.5.9.1 YEDEK RAPORU ===")
    print(f"Dosya kaydı: {len(records)} | Yeni/değişen: {changed} | Değişmeyen: {unchanged}")
    print(f"Hata: {len(errors)} | Süre: {time.time()-start:.1f} sn")
    print(f"Snapshot: {snapshot_dir}")
    if errors:
        print("SONUÇ: BAŞARISIZ - state.json güncellenmedi; hatalı snapshot korunuyor.")
        return 1
    print("SONUÇ: BAŞARILI - snapshot ve blob doğrulaması tamamlandı.")
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"KRİTİK HATA: {exc}")
        sys.exit(2)
