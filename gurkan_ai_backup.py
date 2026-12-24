#!/usr/bin/env python3
"""GURKAN AI sürüm yedekleyici: aynı dosya içeriğini tekrar tekrar yedeklemez."""
from pathlib import Path
from datetime import datetime
import argparse, hashlib, json, re, zipfile

def sha256(path: Path) -> str:
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--source', required=True, help='Yedeklenecek uygulama .py dosyası')
    p.add_argument('--backup-dir', default='backups/versions')
    args=p.parse_args()
    source=Path(args.source).resolve()
    if not source.is_file():
        raise SystemExit(f'HATA: Uygulama dosyası bulunamadı: {source}')
    digest=sha256(source)
    text=source.read_text(encoding='utf-8',errors='replace')
    m=re.search(r'APP_VERSION\s*=\s*[\"\']([^\"\']+)',text)
    version=m.group(1) if m else 'surum-bilinmiyor'
    dest=Path(args.backup_dir).resolve()
    dest.mkdir(parents=True,exist_ok=True)
    manifest=dest/'manifest.json'
    records=[]
    if manifest.exists():
        try: records=json.loads(manifest.read_text(encoding='utf-8'))
        except Exception: records=[]
    for item in records:
        if item.get('sha256')==digest and Path(item.get('archive','')).is_file():
            print(f'YEDEK ZATEN VAR: {item["archive"]}')
            print(f'Sürüm: {version} | SHA256: {digest[:16]}…')
            return
    stamp=datetime.now().strftime('%Y%m%d_%H%M%S')
    safe=re.sub(r'[^A-Za-z0-9_.-]+','_',version)
    archive=dest/f'GURKAN_AI_{safe}_{stamp}.zip'
    metadata={'version':version,'created_at':datetime.now().isoformat(timespec='seconds'),'source_name':source.name,'sha256':digest}
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        z.write(source,arcname=source.name)
        z.writestr('backup_info.json',json.dumps(metadata,ensure_ascii=False,indent=2))
    records.append({**metadata,'archive':str(archive)})
    manifest.write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'YEDEK TAMAM: {archive}')
    print(f'Sürüm: {version} | SHA256: {digest[:16]}…')

if __name__=='__main__': main()
