"""GURKAN AI orkestratör yönlendirme ve çevrimdışı model testleri."""
import sys
import ast
from pathlib import Path

from unittest.mock import Mock

import pytest
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import gurkan_ai_orchestrator_v8_0 as orchestrator


def test_v80_hub_syntax_and_orchestrator_tab_integration():
    hub_path = ROOT / "gurkan_ai_hub_v8_0.py"
    source = hub_path.read_text(encoding="utf-8")
    ast.parse(source, filename=str(hub_path))
    compile(source, str(hub_path), "exec")
    assert 'APP_VERSION = "v8.2"' in source
    assert '{APP_VERSION} Akıllı Orkestratör (Otomatik Yönlendirici)' in source
    assert 'st.caption(model_summary(result.get("trace", [])))' in source
    assert "🚀 Orkestratörü Çalıştır" in source
    assert 'st.expander("🔍 Çalışma İzi (Trace JSON)")' in source
    assert "from gurkan_ai_orchestrator_v8_0 import orchestrate" in source
    assert "provider_mode=provider_mode" in source
    assert "result = orchestrate(" in source
    assert "st.session_state.v80_result = result" in source
    assert "Otomatik Hibrit (Yerel LM Studio → Ücretsiz Bulut)" in source
    assert "KVKK PII maskeleme zorunlu olarak açık" in source


@pytest.mark.parametrize(
    "prompt,specialist",
    [
        ("Python kodu yaz ve bug debug et", "kodlama"),
        ("RAG bilgi bankasında araştır ve kaynakları doğrula", "arastirma"),
        ("YouTube sosyal medya için B2B içerik metni yaz", "icerik"),
        ("Finansal anomaliyi analiz et", "analiz"),
    ],
)
def test_single_specialist_routing(prompt, specialist):
    tasks = orchestrator.route_request(prompt)
    assert [task.specialist for task in tasks] == [specialist]


def test_multi_task_routing_and_synthesis():
    result = orchestrator.orchestrate(
        "Hem finansal anomaliyi analiz et hem yönetici özeti yaz",
        llm_call=lambda instruction, specialist: f"{specialist}: {instruction}",
    )
    assert {item["specialist"] for item in result["tasks"]} == {"analiz", "icerik"}
    assert "Analiz AI" in result["answer"]
    assert "İçerik AI" in result["answer"]
    assert len(result["trace"]) == 2
    assert all(item["status"] == "ok" for item in result["trace"])


def test_proxy_error_uses_clean_fallback(monkeypatch):
    technical_error = "ConnectionError: ('Connection aborted.', RemoteDisconnected('peer closed'))"

    monkeypatch.setattr(requests, "post", Mock(side_effect=requests.ConnectionError(technical_error)))
    result = orchestrator.orchestrate("Finans anomalisini analiz et", timeout=0.01)
    assert result["trace"][0]["status"] == "fallback"
    assert technical_error not in str(result)
    assert result["trace"][0]["attempts"][0]["status"] == "connection_error"
    assert "ConnectionError:" not in result["answer"]
    assert "RemoteDisconnected" not in result["answer"]
    assert result["trace"][0]["duration_ms"] >= 0


def test_proxy_uses_first_available_model_when_configured_model_is_missing(monkeypatch, model_response):
    models = model_response(payload={"data": [{"id": "loaded/model-1"}, {"id": "loaded/model-2"}]})
    monkeypatch.setattr(requests, "get", Mock(return_value=models))
    post = Mock(side_effect=[model_response(status=404), model_response("Yanıt hazır.")])
    monkeypatch.setattr(requests, "post", post)
    result = orchestrator.orchestrate("Kod üret", provider_mode="proxy_8085", model="stale-model")
    assert result["tasks"][0]["output"] == "Yanıt hazır."
    assert result["trace"][0]["model_used"] == "loaded/model-1"
    seen = [call.kwargs for call in post.call_args_list]
    assert [call["json"]["model"] for call in seen] == ["stale-model", "loaded/model-1"]
    assert all(call["headers"]["Connection"] == "close" for call in seen)
    assert all(call["timeout"] == (3.05, 180) for call in seen)
    assert all(call["json"]["max_tokens"] == 2048 for call in seen)


def test_proxy_connection_drop_retries_once(monkeypatch, model_response):
    sleeps = []
    monkeypatch.setattr(orchestrator.time, "sleep", sleeps.append)
    post = Mock(side_effect=[requests.ConnectionError("socket closed"), model_response("Tekrar deneme başarılı.")])
    monkeypatch.setattr(requests, "post", post)
    result = orchestrator.orchestrate("Kod üret", provider_mode="proxy_8085", model="loaded/model")
    assert result["tasks"][0]["output"] == "Tekrar deneme başarılı."
    assert post.call_count == 2
    assert sleeps == [0.15]
    assert not result["trace"][0]["fallback_triggered"]


def test_hybrid_falls_back_to_cloud_and_forces_kvkk_masking(monkeypatch, model_response):
    cloud_key = "test-secret-cloud-key"
    monkeypatch.setenv("GURKAN_CLOUD_PROFILE", "groq")
    monkeypatch.setenv("GURKAN_CLOUD_BASE_URL", "https://cloud.example/v1")
    monkeypatch.setenv("GURKAN_CLOUD_API_KEY", cloud_key)
    monkeypatch.setenv("GURKAN_CLOUD_MODEL", "free-model")
    post = Mock(side_effect=[requests.ConnectionError("local server unavailable"), model_response("Bulut yanıtı.")])
    monkeypatch.setattr(requests, "post", post)
    result = orchestrator.orchestrate(
        "Python kodu üret; TCKN 10000000146 ve kişi deneme@example.com",
        provider_mode="hibrit",
        kvkk_maskele=False,
    )
    local, cloud = post.call_args_list
    assert local.args[0] == f"{orchestrator.LOCAL_BASE_URL}/chat/completions"
    assert cloud.args[0] == "https://cloud.example/v1/chat/completions"
    assert cloud.kwargs["headers"]["Authorization"] == f"Bearer {cloud_key}"
    assert cloud.kwargs["json"]["model"] == "free-model"
    assert "10000000146" not in str(cloud.kwargs["json"])
    assert "deneme@example.com" not in str(cloud.kwargs["json"])
    assert result["trace"][0]["provider_used"] == "bulut_api"
    assert result["trace"][0]["kvkk_maskele"] is True
    trace_text = str(result["trace"])
    assert cloud_key not in trace_text
    assert "10000000146" not in trace_text
    assert "deneme@example.com" not in trace_text


def test_qwen_requests_no_think_and_removes_think_block(monkeypatch, model_response):
    post = Mock(return_value=model_response("Özet <think>gizli akıl yürütme</think> hazır."))
    monkeypatch.setattr(requests, "post", post)
    answer = orchestrator.orchestrate("Kod yaz", provider_mode="yerel")["tasks"][0]["output"]
    assert "/no_think" in post.call_args.kwargs["json"]["messages"][1]["content"]
    assert answer == "Özet  hazır."
    assert "<think>" not in answer


def test_complete_prompt_uses_one_direct_hybrid_call(monkeypatch, model_response):
    post = Mock(return_value=model_response("Tek çağrı sonucu"))
    monkeypatch.setattr(requests, "post", post)
    result = orchestrator.complete_prompt("B2B SaaS notu yaz", timeout=120, max_tokens=1050)
    assert result["status"] == "ok"
    assert result["content"] == "Tek çağrı sonucu"
    post.assert_called_once()
    params = post.call_args.kwargs
    assert "İçerik AI" in params["json"]["messages"][0]["content"]
    assert params["timeout"] == (3.05, 120)
    assert params["json"]["max_tokens"] == 1050


def test_mock_lm_studio_routing_e2e(monkeypatch, model_response):
    post = Mock(return_value=model_response("Test hazır."))
    monkeypatch.setattr(requests, "post", post)
    result = orchestrator.orchestrate(
        "Python kodu için kısa bir test yaz", provider_mode="yerel", base_url=orchestrator.LOCAL_BASE_URL,
        model="qwen/qwen3-8b", timeout=8,
    )
    assert post.call_args.args[0] == "http://127.0.0.1:1234/v1/chat/completions"
    assert post.call_args.kwargs["timeout"] == (3.05, 8)
    assert result["trace"][0]["specialist"] == "kodlama"
    assert result["trace"][0]["status"] == "ok"
    assert result["trace"][0]["provider_used"] == "yerel_lmstudio"
    assert result["answer"].strip()
