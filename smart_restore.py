#!/usr/bin/env python3
"""GURKAN AI Smart Backup restore helper. Writes to a separate staging folder by default."""
import argparse, hashlib, json, shutil
from pathlib import Path

def digest(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for c in iter(lambda:f.read(1024*1024),b""): h.update(c)
    return h.hexdigest()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("snapshot", help="Snapshot klasörünün yolu")
    ap.add_argument("--backup-dir", default="GURKAN_AI_BACKUPS")
    ap.add_argument("--output", default="GURKAN_AI_RESTORE_STAGING")
    a=ap.parse_args()
    snap=Path(a.snapshot).resolve()
    # Ön validasyon: snapshot ve manifest varlığını kontrol et
    if not snap.is_dir():
        raise FileNotFoundError(f"Snapshot klasörü bulunamadı: {snap}")
    manifest_path = snap / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Manifest dosyası bulunamadı: {manifest_path}")
    backup=Path(a.backup_dir).resolve()
    if not backup.is_absolute(): backup=Path.cwd()/backup
    if not backup.is_dir():
        raise FileNotFoundError(f"Backup klasörü bulunamadı: {backup}")
    manifest=json.loads(manifest_path.read_text(encoding="utf-8"))
    out=Path(a.output).resolve(); out.mkdir(parents=True,exist_ok=True)
    restored=0
    for rel, rec in manifest["files"].items():
        blob=backup/"blobs"/rec["sha256"][:2]/rec["sha256"]
        if not blob.is_file() or digest(blob)!=rec["sha256"]:
            raise RuntimeError("Blob eksik veya bozuk: "+rel)
        target=out/rel
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(blob,target); restored+=1
    print(f"{restored} dosya şu klasöre çıkarıldı: {out}")
    print("Bu işlem aktif dosyaların üzerine yazmaz. Kontrol ettikten sonra elle taşıyın.")
if __name__=="__main__": main()
