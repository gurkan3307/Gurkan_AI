"""KVKK teknik koruma ve orkestratör PII maskeleme testleri."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modules.kvkk_uyum import (  # noqa: E402
    denetim_logla,
    geri_coz,
    maskele,
    riza_kaydet,
    tenant_verisi_imha_et,
    uyum_raporu_uret,
)
import gurkan_ai_orchestrator_v8_0 as orchestrator  # noqa: E402
from modules import model_router  # noqa: E402


def test_pii_types_are_masked_and_reversible():
    original = (
        "TCKN 10000000146, IBAN TR330006100519786457841326, "
        "telefon 0532 123 45 67, e-posta kisi@example.com, kart 4111 1111 1111 1111"
    )
    masked, mapping = maskele(original)
    for token in ("[TCKN_1]", "[IBAN_1]", "[TELEFON_1]", "[EPOSTA_1]", "[KART_1]"):
        assert token in masked
        assert token in mapping
    assert geri_coz(masked, mapping) == original


def test_invalid_eleven_digit_value_is_not_masked_as_tckn():
    value = "12345678901"
    masked, mapping = maskele(f"Numara: {value}")
    assert value in masked
    assert not any(token.startswith("[TCKN_") for token in mapping)


def test_tenant_destruction_is_isolated_and_traversal_is_rejected(tmp_path):
    root = tmp_path / "allowed"
    root.mkdir()
    first = root / "tenant-a"
    second = root / "tenant-b"
    first.mkdir()
    second.mkdir()
    (first / "personal.txt").write_text("test data", encoding="utf-8")
    (second / "keep.txt").write_text("keep", encoding="utf-8")

    summary = tenant_verisi_imha_et("tenant-a", root)
    assert summary["deleted"] is True
    assert summary["files_deleted"] == 1
    assert not first.exists()
    assert (second / "keep.txt").read_text(encoding="utf-8") == "keep"
    with pytest.raises(ValueError):
        tenant_verisi_imha_et("../tenant-b", root)
    assert (second / "keep.txt").exists()


def test_tenant_symlink_escape_is_rejected(tmp_path):
    root = tmp_path / "allowed"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    protected = outside / "keep.txt"
    protected.write_text("outside", encoding="utf-8")
    link = root / "tenant-link"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Symlink oluşturulamıyor: {exc}")
    with pytest.raises(ValueError):
        tenant_verisi_imha_et("tenant-link", root)
    assert protected.read_text(encoding="utf-8") == "outside"


def test_audit_is_append_only_utc_and_does_not_store_raw_pii(tmp_path):
    root = tmp_path / "audit-root"
    root.mkdir()
    riza_kaydet("tenant-a", "analiz", "v1 kisi@example.com", base_dir=root)
    denetim_logla("tenant-a", "silme", "v1", base_dir=root)
    lines = (root / "tenant-a" / "kvkk_audit.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    records = [json.loads(line) for line in lines]
    assert records[0]["timestamp_utc"].endswith("+00:00")
    assert records[0]["consent"] is True
    assert "kisi@example.com" not in "\n".join(lines)


def test_uyum_report_marks_external_api_article_9_warning():
    report = uyum_raporu_uret("dış API")
    assert report["calisma_modu"] == "dis_api"
    assert "Md. 9" in report["kvkk_md_9_uyarisi"]
    assert report["hukuki_uyum_beyani"] is False


def test_orchestrator_masks_model_payload_and_trace(monkeypatch):
    raw_tckn = "10000000146"
    raw_email = "kisi@example.com"
    captured = {}

    class Response:
        status_code = 200

        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": "Kod taslağı hazır."}}]}

    def fake_get(*args, **kwargs):
        raise model_router.requests.ConnectionError("proxy disabled in test")

    def fake_post(url, *, json, headers, timeout, allow_redirects):
        assert not allow_redirects
        captured["url"] = url
        captured["payload"] = json
        captured["headers"] = headers
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setattr(model_router.requests, "get", fake_get)
    monkeypatch.setattr(model_router.requests, "post", fake_post)
    prompt = f"Python kodu üret; müşteri TCKN {raw_tckn} ve e-posta {raw_email}"
    result = orchestrator.orchestrate(prompt, kvkk_maskele=True)
    payload_text = json.dumps(captured["payload"], ensure_ascii=False)
    trace_text = json.dumps(result["trace"], ensure_ascii=False)
    assert captured["url"] == f"{orchestrator.LOCAL_BASE_URL}/chat/completions"
    assert raw_tckn not in payload_text and raw_email not in payload_text
    assert raw_tckn not in trace_text and raw_email not in trace_text
    assert "[TCKN_1]" in payload_text and "[EPOSTA_1]" in payload_text


def test_orchestrator_masks_pii_in_trace_error():
    raw_email = "trace-person@example.com"

    def failing_call(instruction, specialist):
        raise RuntimeError(f"proxy rejected request for {raw_email}")

    result = orchestrator.orchestrate(
        f"Python kodu üret, iletişim {raw_email}", kvkk_maskele=True, llm_call=failing_call
    )
    trace_text = json.dumps(result["trace"], ensure_ascii=False)
    assert raw_email not in trace_text
    assert "[EPOSTA_1]" in trace_text
