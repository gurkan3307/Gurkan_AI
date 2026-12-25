"""Sektörel RAG ve pipeline güvenlik testleri; tüm dosyalar tmp_path içindedir."""
import ast
import io
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modules.sektorel_rag import (  # noqa: E402
    CATEGORIES as RAG_CATEGORIES,
    aksiyon_plani_uret,
    not_icerigini_guvenli_oku,
    sektorel_rag_ara,
)
import gurkan_ai_pipeline_v8_0 as pipeline  # noqa: E402
import gurkan_ai_sektorel_uret_v8_0 as producer  # noqa: E402


def _write_index(root: Path):
    root.mkdir(parents=True)
    metadata = [
        {"yol": "Sektorel_Bilgi_Bankasi/kvkk_mevzuat/kvkk-notu.md", "klasor": "Sektorel_Bilgi_Bankasi", "baslik": "KVKK saklama kontrolü", "url": "https://example.test/kvkk"},
        {"yol": "Sektorel_Bilgi_Bankasi/finans_muhasebe/fatura.md", "klasor": "Sektorel_Bilgi_Bankasi", "baslik": "Fatura mutabakatı", "url": ""},
    ]
    (root / "meta.json").write_text(json.dumps(metadata), encoding="utf-8")
    np.save(root / "emb.npy", np.asarray([[1, 0], [0, 1]], dtype=np.float32))


def test_rag_category_filter_and_scores_use_existing_index_layout(tmp_path):
    index_dir = tmp_path / "indeks"
    _write_index(index_dir)
    result = sektorel_rag_ara("kvkk", indeks_dir=index_dir, kategori="kvkk_mevzuat", encoder=lambda _: [0.9, 0.1])
    assert result["durum"] == "ok"
    assert len(result["sonuclar"]) == 1
    assert result["sonuclar"][0]["yol"].endswith("kvkk-notu.md")
    assert result["sonuclar"][0]["baslik"] == "KVKK saklama kontrolü"
    assert result["sonuclar"][0]["skor"] == pytest.approx(0.9)


def test_all_eleven_categories_are_supported_by_producer_pipeline_and_rag(tmp_path):
    categories = (
        "kvkk_mevzuat", "finans_muhasebe", "eticaret_pazaryeri", "b2b_satis_otomasyon", "yazilim_ai_saas",
        "saglik_klinik_otomasyon", "siber_guvenlik_ai_denetim", "lojistik_tedarik_uretim",
        "ik_ise_alim_operasyon", "pazarlama_medya_ugc", "enerji_muhendislik",
    )
    assert set(RAG_CATEGORIES) == set(pipeline.CATEGORIES) == set(producer.CATEGORIES) == set(categories)
    index_dir = tmp_path / "eleven-category-index"
    index_dir.mkdir()
    metadata = [{"yol": f"Sektorel_Bilgi_Bankasi/{category}/not.md", "baslik": category} for category in categories]
    (index_dir / "meta.json").write_text(json.dumps(metadata), encoding="utf-8")
    np.save(index_dir / "emb.npy", np.tile(np.asarray([[1, 0]], dtype=np.float32), (len(categories), 1)))
    for category in categories:
        result = sektorel_rag_ara("iş akışı", indeks_dir=index_dir, kategori=category, encoder=lambda _: [1, 0])
        assert result["durum"] == "ok"
        assert result["sonuclar"][0]["kategori"] == category


@pytest.mark.parametrize("state", ["missing", "empty"])
def test_rag_missing_or_empty_index_returns_turkish_warning(tmp_path, state):
    index_dir = tmp_path / "indeks"
    if state == "empty":
        index_dir.mkdir()
        (index_dir / "meta.json").write_text("[]", encoding="utf-8")
        np.save(index_dir / "emb.npy", np.empty((0, 2), dtype=np.float32))
    result = sektorel_rag_ara("sorgu", indeks_dir=index_dir, encoder=lambda _: [1, 0])
    assert result["durum"] in {"indeks_yok", "indeks_bos"}
    assert result["uyari"]
    assert result["sonuclar"] == []


def test_note_preview_rejects_path_traversal(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    outside = tmp_path / "outside.md"
    outside.write_text("Gizli içerik", encoding="utf-8")
    result = not_icerigini_guvenli_oku("../outside.md", vault)
    assert result["durum"] == "guvenlik_engeli"
    assert result["icerik"] is None


def test_note_preview_missing_file_returns_turkish_warning(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    result = not_icerigini_guvenli_oku("Sektorel_Bilgi_Bankasi/kvkk_mevzuat/yok.md", vault)
    assert result["durum"] == "bulunamadi"
    assert "bulunamadı" in result["uyari"]


def test_note_preview_reads_only_file_inside_vault(tmp_path):
    vault = tmp_path / "vault"
    note = vault / "Sektorel_Bilgi_Bankasi" / "kvkk_mevzuat" / "not.md"
    note.parent.mkdir(parents=True)
    note.write_text("# KVKK\nİçerik", encoding="utf-8")
    result = not_icerigini_guvenli_oku("Sektorel_Bilgi_Bankasi/kvkk_mevzuat/not.md", vault)
    assert result["durum"] == "ok"
    assert "# KVKK" in result["icerik"]


def test_action_plan_uses_mocked_llm_and_lists_source_paths():
    called = []
    sources = [
        {"baslik": "KVKK erişim kontrolü", "yol": "Sektorel_Bilgi_Bankasi/kvkk_mevzuat/erisim.md", "icerik": "Rol bazlı erişim, kayıt ve periyodik gözden geçirme."},
        {"baslik": "Saklama süresi", "yol": "Sektorel_Bilgi_Bankasi/kvkk_mevzuat/saklama.md", "icerik": "Saklama süresi ve imha prosedürü."},
    ]

    def fake_llm(prompt):
        called.append(prompt)
        return "## Kısa Durum Özeti\nKontroller tanımlanmalı.\n\n## Uygulanabilir 5 Adımlı Aksiyon Planı\n1. Sorumlu ata."

    result = aksiyon_plani_uret(sources, llm_call=fake_llm)
    assert result["durum"] == "ok"
    assert len(called) == 1
    assert "KVKK erişim kontrolü" in called[0]
    assert "## Kullanılan Kaynak Dosyalar" in result["markdown"]
    assert "erisim.md" in result["markdown"]


def test_action_plan_local_model_error_returns_clear_warning():
    result = aksiyon_plani_uret(
        [{"baslik": "Not", "yol": "not.md", "icerik": "İçerik"}],
        llm_call=lambda _: (_ for _ in ()).throw(ConnectionError("offline")),
    )
    assert result["durum"] == "model_hatasi"
    assert "Yerel LM Studio" in result["uyari"]


def test_pipeline_dry_run_does_not_index_or_write_vault(tmp_path):
    vault = tmp_path / "vault"
    calls = []

    def runner(command):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, json.dumps({"dry_run": True, "olusturuldu": 0, "secildi": 1}), "")

    result = pipeline.run_pipeline(kategori="kvkk_mevzuat", limit=1, kasa=vault, apply=False, runner=runner)
    assert result["durum"] == "ok"
    assert result["dry_run"] is True
    assert len(calls) == 1
    assert "--dry-run" in calls[0]
    assert not vault.exists()


def test_pipeline_custom_tmp_vault_never_runs_production_indexer(tmp_path):
    vault = tmp_path / "vault"
    sector_root = vault / "Sektorel_Bilgi_Bankasi" / "kvkk_mevzuat"
    sector_root.mkdir(parents=True)
    (sector_root / "note.md").write_text("---\nkategori: kvkk_mevzuat\ntarih: 2020-01-01\n---\n# Not\n", encoding="utf-8")
    calls = []

    def runner(command):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, json.dumps({"dry_run": False, "olusturuldu": 1}), "")

    result = pipeline.run_pipeline(kasa=vault, apply=True, runner=runner)
    assert len(calls) == 1
    assert result["indeks"] == "ozel_kasa_icin_atlandi"
    assert result["tazelik"]["taranan"] == 1


def test_hub_has_category_filtered_sector_rag_integration():
    hub_path = ROOT / "gurkan_ai_hub_v8_0.py"
    source = hub_path.read_text(encoding="utf-8")
    ast.parse(source, filename=str(hub_path))
    assert 'APP_VERSION = "v8.2"' in source
    assert "33000" in source
    assert 'st.button("🔎 Sektörel RAG Arama"' in source
    assert 'elif modül == "🔎 Sektörel RAG Arama"' in source
    assert "sektorel_rag_ara(" in source
    assert "not_icerigini_guvenli_oku" in source
    assert 'st.expander("Not içeriğini önizle"' in source
    assert "Bulunan Kaynaklardan Aksiyon Planı Üret (Qwen)" in source
    assert source.count('key="sector_rag_action_plan_btn"') == 1
    assert "st.download_button(" in source
    assert 'indeks_dir=BASE_DIR / "indeks"' in source


def test_pipeline_cli_is_safe_by_default_and_emits_json(tmp_path, monkeypatch, capsys):
    def fake_pipeline(**kwargs):
        assert kwargs["apply"] is False
        return {"durum": "ok", "dry_run": True, "uretim": {"olusturuldu": 0}}

    monkeypatch.setattr(pipeline, "run_pipeline", fake_pipeline)
    assert pipeline.main(["--kategori", "kvkk_mevzuat", "--limit", "1", "--kasa", str(tmp_path / "vault")]) == 0
    assert json.loads(capsys.readouterr().out)["dry_run"] is True


def test_pipeline_run_captures_stdout_and_streams_stderr_with_utf8(monkeypatch, capsys):
    command = [
        sys.executable, "-c",
        "import os,sys; print(os.getenv('PYTHONUTF8')+'|'+os.getenv('PYTHONIOENCODING')); print('[1/1] OK | Türkçe', file=sys.stderr, flush=True)",
    ]
    captured = {}

    class FakeProcess:
        def __init__(self, args, **kwargs):
            captured.update(kwargs)
            self.stdout = io.StringIO("1|utf-8\n")
            self.stderr = io.StringIO("[1/1] OK | Türkçe\n")

        def wait(self):
            return 0

    monkeypatch.setattr(pipeline.subprocess, "Popen", FakeProcess)
    completed = pipeline._run(command)
    output = capsys.readouterr()
    assert completed.returncode == 0
    assert completed.stdout.strip() == "1|utf-8"
    assert "[1/1] OK | Türkçe" in completed.stderr
    assert "[1/1] OK | Türkçe" in output.err
    assert captured["env"]["PYTHONUTF8"] == "1"
    assert captured["env"]["PYTHONIOENCODING"] == "utf-8"
    assert captured["errors"] == "replace"
