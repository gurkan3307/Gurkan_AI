"""v8.2 profilleri, hata geçişleri ve veri sınırı. Tüm HTTP yanıtları sahtedir."""
from unittest.mock import Mock

import pytest
import requests

import gurkan_ai_orchestrator_v8_0 as orchestrator
from modules.model_router import LOCAL_BASE_URL, LOCAL_MODEL, ModelProfile, ModelRouter


@pytest.fixture
def cloud(monkeypatch):
    monkeypatch.setenv("GURKAN_CLOUD_API_KEY", "mock-key-82")
    monkeypatch.setenv("GURKAN_CLOUD_BASE_URL", "https://model.example/v1")
    monkeypatch.setenv("GURKAN_CLOUD_MODEL", "test/qwen-backup")


@pytest.fixture
def post(monkeypatch):
    mock = Mock()
    monkeypatch.setattr(requests, "post", mock)
    return mock


@pytest.mark.parametrize("task,temp,timeout,tokens", [
    ("kodlama", 0.1, 180, 2048),
    ("analiz", 0.2, 150, 1600),
    ("hizli_ozet", 0.2, 60, 384),
    ("uzun_rapor", 0.3, 240, 4096),
    ("genel", 0.3, 120, 1050),
])
def test_profiles_reach_lm_studio(task, temp, timeout, tokens, post, model_response):
    post.return_value = model_response("Hazır.")
    result = ModelRouter().complete("Yaz", task)
    post.assert_called_once()
    assert post.call_args.args == ("http://127.0.0.1:1234/v1/chat/completions",)
    params = post.call_args.kwargs
    assert params["allow_redirects"] is False
    assert "Authorization" not in params["headers"]
    assert params["timeout"] == (3.05, timeout)
    body = params["json"]
    assert (body["model"], body["temperature"], body["max_tokens"]) == (LOCAL_MODEL, temp, tokens)
    assert body["messages"][1]["content"] == "/no_think\nYaz"
    assert result["task_type"] == task
    assert result["model_used"] == LOCAL_MODEL
    assert result["provider_used"] == "yerel_lmstudio"
    assert result["latency_ms"] >= 0
    assert result["fallback_triggered"] is False
    assert len(result["attempts"]) == 1


def test_task_model_override_is_scoped(monkeypatch, post, model_response):
    monkeypatch.setenv("GURKAN_MODEL_KODLAMA", "loaded/coder")
    router = ModelRouter()
    assert router.select_profile("bilinmeyen") == router.select_profile("genel")
    assert router.select_profile("genel").model == LOCAL_MODEL
    post.return_value = model_response("Kod")
    assert router.complete("Python", "kodlama")["model_used"] == "loaded/coder"
    assert post.call_args.kwargs["json"]["messages"][1]["content"] == "Python"


@pytest.mark.parametrize("failure,reason", [
    (503, "http_503"), (502, "http_502"), (requests.Timeout(), "timeout"),
    (requests.ConnectionError(), "connection_error"), ("   ", "empty"), (None, "empty"),
    ("<think>yalnız düşünce</think>", "empty"), ("<think>yarım", "empty"),
])
def test_cloud_fallback(failure, reason, post, model_response, cloud):
    if isinstance(failure, int):
        failure = model_response(status=failure)
    elif not isinstance(failure, Exception):
        failure = model_response(failure)
    post.side_effect = [failure, model_response("<THINK>özel\nmetin</THINK>Sonuç")]
    result = ModelRouter().complete("Analiz et", "analiz")
    assert result["content"] == "Sonuç"
    assert result["status"] == "ok"
    assert result["fallback_triggered"] is True
    assert result["model_used"] == "test/qwen-backup"
    assert result["provider_used"] == "bulut_api"
    assert [item["status"] for item in result["attempts"]] == [reason, "ok"]
    local, backup = post.call_args_list
    assert local.args[0] == f"{LOCAL_BASE_URL}/chat/completions"
    assert "Authorization" not in local.kwargs["headers"]
    assert backup.args[0] == "https://model.example/v1/chat/completions"
    assert backup.kwargs["json"]["messages"][1]["content"] == "/no_think\nAnaliz et"
    assert "mock-key-82" not in str(result)


def test_explicit_local_backup_without_cloud(post, model_response):
    backup = ModelProfile(model="loaded/backup")
    post.side_effect = [model_response(payload={"choices": []}), model_response("Yanıt")]
    result = ModelRouter(fallback_profile=backup).complete("İstek")
    assert result["fallback_triggered"]
    assert result["model_used"] == backup.model
    assert post.call_args.kwargs["json"]["messages"][1]["content"] == "İstek"


def test_rag_context_and_prompt_masked_before_cloud(monkeypatch, post, model_response, cloud):
    monkeypatch.setattr("modules.uzman_ajanlar.bilgi_bankasi_sor", lambda _: "İletişim rag@example.com")
    post.side_effect = [requests.Timeout(), model_response("Yanıt mock-key-82")]
    result = orchestrator.orchestrate("Kaynak araştır 10000000146 mock-key-82", kvkk_maskele=False)
    payload = str(post.call_args.kwargs["json"])
    assert "[TCKN_1]" in payload and "[EPOSTA_1]" in payload
    assert "Bilgi bankası/RAG" in payload
    assert result["trace"][0]["kvkk_maskele"] is True
    for private in ("rag@example.com", "10000000146", "mock-key-82"):
        assert private not in payload and private not in str(result)


def test_external_backup_forces_masking_even_with_local_label(post, model_response):
    backup = ModelProfile(base_url="https://127.0.0.1.example/v1", model="backup")
    post.side_effect = [requests.Timeout(), model_response("Hazır")]
    result = ModelRouter(fallback_profile=backup).complete("a@example.org", system="10000000146")
    messages = post.call_args.kwargs["json"]["messages"]
    assert messages[0]["content"] == "[TCKN_1]"
    assert messages[1]["content"] == "[EPOSTA_1]"
    assert result["kvkk_maskele"] is True


def test_all_providers_down_clean_result_and_refundable_tasks(post, cloud):
    post.side_effect = [requests.Timeout("ham hata"), requests.ConnectionError("mock-key-82")] * 2
    result = orchestrator.orchestrate("Hem Python kodu yaz hem finans analizi yap")
    assert post.call_count == 4
    assert "yanıt alınamadı" in result["answer"]
    assert all(raw not in str(result) for raw in ("ham hata", "mock-key-82", "ConnectionError", "Timeout"))
    assert [task["status"] for task in result["tasks"]] == ["fallback", "fallback"]
    for item in result["trace"]:
        assert item["status"] == "fallback" and item["fallback_triggered"]
        assert item["model_used"] is None and item["latency_ms"] >= 0
        assert [a["status"] for a in item["attempts"]] == ["timeout", "connection_error"]


def test_task_telemetry_and_single_line_summary(post, model_response, cloud):
    post.side_effect = [model_response("Özet"), model_response(status=503), model_response("Analiz")]
    result = orchestrator.orchestrate("Hem finans analizi yap hem yönetici özeti yaz")
    trace = result["trace"]
    assert [t["task_type"] for t in trace] == ["hizli_ozet", "analiz"]
    assert [t["fallback_triggered"] for t in trace] == [False, True]
    assert all(t["status"] == "ok" for t in result["tasks"])
    summary = orchestrator.model_summary(trace)
    assert len(summary.splitlines()) == 1
    assert "LM Studio / qwen/qwen3-8b" in summary and "Bulut API / test/qwen-backup" in summary
    assert "Yedek denendi" in summary


@pytest.mark.parametrize("mode,status", [("yerel", 503), ("hibrit", 401), ("hibrit", 307)])
def test_no_unintended_cloud_transition(mode, status, post, model_response, cloud):
    post.return_value = model_response(status=status)
    result = ModelRouter(provider_mode=mode).complete("İstek")
    post.assert_called_once()
    assert result["status"] == "fallback"
    assert not result["fallback_triggered"]


def test_missing_cloud_config_no_request(post):
    result = ModelRouter(provider_mode="bulut").complete("İstek")
    post.assert_not_called()
    assert result["status"] == "fallback"
    assert result["attempts"] == []
    assert "eksik" in result["error"]


@pytest.mark.parametrize("prompt,expected", [
    ("Python kodu yaz", "kodlama"),
    ("Finans analizi yap", "analiz"),
    ("Hızlı özet çıkar", "hizli_ozet"),
    ("Detaylı bir rapor hazırla", "uzun_rapor"),
    ("Metin yaz", "genel"),
])
def test_specialists_choose_task_profile(prompt, expected, post, model_response):
    post.return_value = model_response("Yanıt")
    result = orchestrator.orchestrate(prompt)
    post.assert_called_once()
    assert result["trace"][0]["task_type"] == expected
    assert "Yedek denenmedi" in orchestrator.model_summary(result["trace"])


def test_discovered_model_timeout_can_still_use_backup(monkeypatch, cloud, post, model_response):
    models = model_response(payload={"data": [{"id": "loaded/other"}]})
    monkeypatch.setattr(requests, "get", Mock(return_value=models))
    post.side_effect = [model_response(status=404), requests.Timeout(), model_response("Yanıt")]
    result = ModelRouter().complete("İstek")
    assert result["status"] == "ok"
    assert [a["model"] for a in result["attempts"]] == [LOCAL_MODEL, "loaded/other", "test/qwen-backup"]


def test_cloud_direct_always_masked(post, model_response, cloud):
    post.return_value = model_response("Yanıt")
    result = orchestrator.complete_prompt("test@example.org", provider_mode="bulut", kvkk_maskele=False)
    assert "[EPOSTA_1]" in post.call_args.kwargs["json"]["messages"][1]["content"]
    assert result["kvkk_maskele"] and not result["fallback_triggered"]
    assert result["provider_used"] == "bulut_api"
