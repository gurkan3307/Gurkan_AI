"""Sektörel generator tests. All generated notes live inside pytest tmp_path."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import gurkan_ai_sektorel_uret_v8_0 as producer  # noqa: E402
from modules.bilgi_tazelik import bayat_notlari_bul  # noqa: E402

CORE_CATEGORIES = (
    "kvkk_mevzuat", "finans_muhasebe", "eticaret_pazaryeri",
    "b2b_satis_otomasyon", "yazilim_ai_saas",
)
NEW_CATEGORIES = (
    "saglik_klinik_otomasyon", "siber_guvenlik_ai_denetim", "lojistik_tedarik_uretim",
    "ik_ise_alim_operasyon", "pazarlama_medya_ugc", "enerji_muhendislik",
)


def _good_body(title="İş akışı"):
    return (
        f"{title} sürecinde sorumlu rol, başlangıç verisi ve tamamlanma ölçütü tanımlanır. "
        "Ekip mevcut iş akışını haftalık örneklemle inceler ve kayıtları ortak bir tabloda toplar. "
        "İlk aşamada bekleme süresi, hata oranı ve tamamlanan iş sayısı baz çizgisi olarak ölçülür. "
        "Otomasyon kuralı küçük bir kullanıcı grubunda denenir; istisnalar insan onayına yönlendirilir. "
        "Yedi günlük deney sonunda başarı oranı, maliyet ve geri dönüş süresi önceki dönemle karşılaştırılır. "
        "Sorumlu kişi sapmaları kaydeder, eşik aşılırsa değişikliği geri alır ve yeni ölçüm planı açar."
    )


def test_topic_file_has_200_actionable_category_titles():
    topics = producer.load_topics(ROOT / "sektorel_konular.txt")
    assert len(topics) >= 200
    counts = {category: 0 for category in producer.CATEGORIES}
    for category, title in topics:
        counts[category] += 1
        assert len(title.split()) >= 5
        assert not re.search(r"\b(?:MÖ\s*)?\d{1,2}\s+[A-Za-zÇĞİÖŞÜçğıöşü]+\b", title)
        assert not re.fullmatch(r"[\w-]+", title)
        assert "ansiklopedi" not in title.casefold()
    assert set(counts) == set(producer.CATEGORIES)
    assert set(producer.CATEGORIES) == set(CORE_CATEGORIES + NEW_CATEGORIES)
    assert all(count >= 40 for category, count in counts.items() if category in CORE_CATEGORIES)
    assert all(count >= 5 for category, count in counts.items() if category in NEW_CATEGORIES)


def test_existing_note_is_loaded_and_never_overwritten(tmp_path):
    topics_file = ROOT / "sektorel_konular.txt"
    category, title = producer.load_topics(topics_file)[0]
    vault = tmp_path / "vault"
    destination = vault / "Sektorel_Bilgi_Bankasi" / category / f"{producer._slug(title)}.md"
    destination.parent.mkdir(parents=True)
    destination.write_text("ORIGINAL NOTE", encoding="utf-8")

    summary = producer.generate(topics_file, vault, kategori=category, limit=2, apply=True,
                                generator=lambda title, category: _good_body(title))
    assert summary["atlanan_mevcut"] >= 1
    assert destination.read_text(encoding="utf-8") == "ORIGINAL NOTE"
    assert summary["olusturuldu"] == 2


def test_dry_run_creates_nothing_under_tmp_vault(tmp_path):
    vault = tmp_path / "not-created-vault"
    summary = producer.generate(ROOT / "sektorel_konular.txt", vault, limit=3, apply=False)
    assert summary["dry_run"] is True
    assert summary["secildi"] == 3
    assert summary["olusturuldu"] == 0
    assert not vault.exists()


def test_generated_frontmatter_is_read_by_freshness_scanner(tmp_path):
    vault = tmp_path / "vault"
    summary = producer.generate(
        ROOT / "sektorel_konular.txt", vault,
        kategori="kvkk_mevzuat", limit=1, apply=True,
        generator=lambda title, category: _good_body(title),
    )
    assert summary["olusturuldu"] == 1
    note_path = Path(summary["notlar"][0]["dosya"])
    content = note_path.read_text(encoding="utf-8")
    for field in ("kategori:", "tarih:", "guncelleme_tarihi:", "revizyon: 1", "etiketler:", "kaynak:"):
        assert field in content
    found = bayat_notlari_bul(vault / "Sektorel_Bilgi_Bankasi", gun=90)
    assert len(found) == 1
    assert found[0]["category"] == "mevzuat"
    assert found[0]["last_updated"]


def test_cli_dry_run_json_does_not_create_vault(tmp_path, capsys):
    vault = tmp_path / "cli-vault"
    code = producer.main(["--kategori", "finans_muhasebe", "--limit", "2", "--kasa", str(vault), "--dry-run"])
    result = json.loads(capsys.readouterr().out)
    assert code == 0
    assert result["secildi"] == 2
    assert result["dry_run"] is True
    assert not vault.exists()


def test_apply_reports_model_error_detail_in_json_and_stderr(tmp_path, capsys):
    summary = producer.generate(
        ROOT / "sektorel_konular.txt", tmp_path / "vault",
        kategori="kvkk_mevzuat", limit=1, apply=True,
        generator=lambda title, category: {
            "status": "fallback", "error": "ConnectionError: LM Studio bağlantısı kesildi"
        },
    )
    captured = capsys.readouterr()
    assert summary["olusturuldu"] == 0
    assert summary["notlar"][0]["durum"] == "model_fallback_atlandi"
    assert summary["notlar"][0]["hata_detay"] == "ConnectionError: LM Studio bağlantısı kesildi"
    assert re.search(
        r"\[1/1\] HATA \(ConnectionError: LM Studio bağlantısı kesildi\) \| Kalan: 0 not \| "
        r"Ort: \d+\.\d sn/not \| Tahmini kalan: ~0\.0 dk \| kvkk_mevzuat/[^\r\n]+",
        captured.err,
    )
    assert captured.out == ""


def test_apply_reports_success_progress_to_stderr(tmp_path, capsys):
    summary = producer.generate(
        ROOT / "sektorel_konular.txt", tmp_path / "vault",
        kategori="kvkk_mevzuat", limit=1, apply=True,
        generator=lambda title, category: _good_body(title),
    )
    assert summary["olusturuldu"] == 1
    stderr = capsys.readouterr().err
    assert re.search(
        r"\[1/1\] OK \| Kalan: 0 not \| Ort: \d+\.\d sn/not \| "
        r"Tahmini kalan: ~0\.0 dk \| kvkk_mevzuat/[^\r\n]+",
        stderr,
    )


def test_apply_cli_keeps_stdout_as_json_and_progress_on_stderr(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(producer, "_generate", lambda title, category: _good_body(title))
    code = producer.main([
        "--kategori", "kvkk_mevzuat", "--limit", "1",
        "--kasa", str(tmp_path / "vault"), "--apply",
    ])
    captured = capsys.readouterr()
    assert code == 0
    summary = json.loads(captured.out)
    assert summary["olusturuldu"] == 1
    assert "[1/1] OK | Kalan: 0 not" in captured.err


def test_gcore_frontmatter_contains_required_obsidian_properties():
    category, title = producer.load_topics(ROOT / "sektorel_konular.txt")[0]
    document = producer._frontmatter(category, title) + _good_body(title)
    for field in producer.GCORE_REQUIRED_FIELDS:
        assert re.search(rf"(?m)^{field}: .+", document)
    assert re.search(r'(?m)^id: "?GCORE-[A-Z]+-\d{6}"?$', document)
    assert producer.kalite_kapisi_dogrula(document)["kabul"] is True


def test_quality_gate_rejects_missing_fields_short_generic_and_duplicate_content():
    category, title = producer.load_topics(ROOT / "sektorel_konular.txt")[0]
    missing = producer.kalite_kapisi_dogrula("---\nid: incomplete\n---\n" + _good_body())
    short = producer.kalite_kapisi_dogrula(producer._frontmatter(category, title) + "Kısa içerik.")
    generic = producer.kalite_kapisi_dogrula(
        producer._frontmatter(category, title) + _good_body().replace("Ekip mevcut", "Bu konu çok önemlidir. Ekip mevcut")
    )
    repeated = producer.kalite_kapisi_dogrula(
        producer._frontmatter(category, title) + _good_body(),
        {producer._content_fingerprint(f"# {title}\n\n" + _good_body())},
    )
    assert missing["kabul"] is False
    assert short["kabul"] is False
    assert generic["kabul"] is False
    assert repeated["kabul"] is False


def test_generate_reports_quality_gate_rejection_without_writing_note(tmp_path, capsys):
    summary = producer.generate(
        ROOT / "sektorel_konular.txt", tmp_path / "vault",
        kategori="kvkk_mevzuat", limit=1, apply=True,
        generator=lambda title, category: "Çok kısa.",
    )
    assert summary["kalite_reddedildi"] == 1
    assert summary["olusturuldu"] == 0
    assert summary["notlar"][0]["durum"] == "kalite_kapisi_reddetti"
    assert not list((tmp_path / "vault").rglob("*.md"))
    assert "HATA" in capsys.readouterr().err
