# -*- coding: utf-8 -*-
"""GURKAN AI read-only quality audit. Never edits or moves notes."""
import argparse
import csv
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlparse

DEFAULT_ROOT = Path(r'D:\GURKANUS27 Yapay Zeka\GURKAN_AI')
DEFAULT_VAULT = Path(r'D:\GURKANUS27 Yapay Zeka\GURKAN_AI_Bilgi_Bankasi')
SOURCE_FOLDER = '10 - Kaynak Kontrollu Bilgiler'


def norm(text):
    text = text.replace('\u2019', "'").replace('\u2018', "'")
    text = text.replace('\u201c', '"').replace('\u201d', '"')
    return re.sub(r'\s+', ' ', text).strip().lower()


def yaml_value(front, key):
    # Deliberately tiny parser for the simple scalar fields written by not_uret.py.
    m = re.search(r'^' + re.escape(key) + r':\s*["\']?(.*?)["\']?\s*$', front, re.M)
    return m.group(1).strip() if m else ''


def parse_note(path):
    text = path.read_text(encoding='utf-8', errors='replace').lstrip('\ufeff')
    front = ''
    body = text
    if text.startswith('---\n'):
        end = text.find('\n---', 4)
        if end >= 0:
            front = text[4:end]
            body = text[end + 4:]
    claims = []
    pending = None
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith('- '):
            pending = stripped[2:].strip()
        elif stripped.startswith('>') and pending is not None:
            quote = stripped[1:].strip()
            if quote:
                claims.append((pending, quote))
            pending = None
        elif stripped and not stripped.startswith('>') and not stripped.startswith('#'):
            # If a new body line separates claim and quote, don't pair across it.
            if not stripped.startswith('```'):
                pending = None
    url = yaml_value(front, 'kaynak_url').strip().strip('"\'')
    source_hash = yaml_value(front, 'kaynak_metin_sha256').strip().strip('"\'')
    declared = yaml_value(front, 'onayli_iddia_sayisi').strip().strip('"\'')
    try:
        declared_count = int(declared)
    except (TypeError, ValueError):
        declared_count = None
    return text, url, source_hash, declared_count, claims


def load_raw_sources(raw_dir):
    by_url = {}
    if not raw_dir.is_dir():
        return by_url
    for path in raw_dir.glob('*.json'):
        try:
            item = json.loads(path.read_text(encoding='utf-8'))
            url = item.get('url', '')
            if url:
                by_url[url] = (path, item)
        except Exception:
            continue
    return by_url


def audit(vault, raw_dir, out_csv):
    target = vault / SOURCE_FOLDER
    if not vault.is_dir():
        raise SystemExit(f'Vault bulunamadi: {vault}')
    if not target.is_dir():
        raise SystemExit(f'Kaynakli not klasoru bulunamadi: {target}')

    raw_by_url = load_raw_sources(raw_dir)
    notes = sorted(target.rglob('*.md'))
    rows = []
    total_claims = 0
    quote_hits = 0
    notes_all_quotes_match = 0
    no_raw = 0
    hash_mismatch = 0
    quote_miss_notes = 0
    count_mismatch = 0

    for path in notes:
        _, url, note_hash, declared_count, claims = parse_note(path)
        total_claims += len(claims)
        raw_entry = raw_by_url.get(url)
        statuses = []
        raw_text = ''
        raw_hash = ''
        raw_path = ''
        if not url:
            statuses.append('KAYNAK_URL_EKSIK')
        if not raw_entry:
            statuses.append('HAM_KAYNAK_BULUNAMADI')
            no_raw += 1
        else:
            raw_path, raw = raw_entry
            raw_text = raw.get('metin', '') or ''
            raw_hash = raw.get('metin_sha256', '') or ''
            if note_hash and raw_hash and note_hash != raw_hash:
                statuses.append('KAYNAK_HASH_UYUSMAZ')
                hash_mismatch += 1

        hits = 0
        misses = 0
        for claim, quote in claims:
            if raw_text and norm(quote) in norm(raw_text):
                hits += 1
                quote_hits += 1
            else:
                misses += 1
        if not claims:
            statuses.append('IDDA_ALINTI_CIFTI_BULUNAMADI')
        if misses:
            statuses.append('EN_AZ_BIR_ALINTI_HAM_KAYNAKTA_BULUNAMADI')
            quote_miss_notes += 1
        elif claims and raw_text:
            notes_all_quotes_match += 1
            statuses.append('ALINTILAR_ESLESTI_SEMANTIK_DOGRULAMA_GEREKLI')
        if declared_count is not None and declared_count != len(claims):
            statuses.append('IDDA_SAYISI_UYUSMAZ')
            count_mismatch += 1
        if not statuses:
            statuses.append('INCELE')

        rows.append({
            'dosya': str(path.relative_to(vault)),
            'kaynak_url': url,
            'ham_kaynak_dosyasi': str(raw_path) if raw_path else '',
            'iddia_sayisi_dosyadan': len(claims),
            'iddia_sayisi_metadata': declared_count if declared_count is not None else '',
            'alinti_eslesen': hits,
            'alinti_eslesmeyen': misses,
            'kaynak_hash_not': note_hash,
            'kaynak_hash_ham': raw_hash,
            'durum': ';'.join(statuses),
        })

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open('w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else [
            'dosya','kaynak_url','ham_kaynak_dosyasi','iddia_sayisi_dosyadan','iddia_sayisi_metadata',
            'alinti_eslesen','alinti_eslesmeyen','kaynak_hash_not','kaynak_hash_ham','durum'])
        writer.writeheader()
        writer.writerows(rows)

    print('\nGURKAN AI - SALT OKUNUR KALITE DENETIMI')
    print('Not klasoru:', target)
    print('Ham kaynak klasoru:', raw_dir)
    print('Not sayisi:', len(notes))
    print('Toplam iddia-alinti cifti:', total_claims)
    print('Ham kaynakta tam eslesen alinti:', quote_hits)
    print('Butun alintilari eslesen not:', notes_all_quotes_match)
    print('Ham kaynak bulunamayan not:', no_raw)
    print('Hash uyusmazligi olan not:', hash_mismatch)
    print('En az bir alintisi eslesmeyen not:', quote_miss_notes)
    print('Metadata iddia sayisi uyusmazligi:', count_mismatch)
    print('Rapor:', out_csv)
    print('\nONEMLI: Alintinin kaynakta bulunmasi, iddianin anlamsal olarak dogru oldugunu tek basina kanitlamaz.')
    print('Bu arac notlari degistirmez, silmez, tasimaz veya internete baglanmaz.')


def main():
    ap = argparse.ArgumentParser(description='Salt okunur GURKAN AI kaynak/iddia denetimi')
    ap.add_argument('--root', default=str(DEFAULT_ROOT), help='GURKAN_AI proje klasoru')
    ap.add_argument('--vault', default=str(DEFAULT_VAULT), help='Obsidian vault klasoru')
    ap.add_argument('--cikti', default=None, help='CSV rapor yolu; varsayilan proje klasoru')
    args = ap.parse_args()
    root = Path(args.root)
    vault = Path(args.vault)
    raw = root / 'ham_kaynaklar'
    out = Path(args.cikti) if args.cikti else root / 'kalite_denetim_raporu.csv'
    audit(vault, raw, out)


if __name__ == '__main__':
    main()
