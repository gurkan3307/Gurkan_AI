"""GURKAN AI v8.0 orkestratör routing, fallback ve canlı proxy testleri."""
import sys
import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import gurkan_ai_orchestrator_v8_0 as orchestrator


def test_v80_hub_syntax_and_orchestrator_tab_integration():
    hub_path = ROOT / "gurkan_ai_hub_v8_0.py"
    source = hub_path.read_text(encoding="utf-8")
    ast.parse(source, filename=str(hub_path))
    compile(source, str(hub_path), "exec")
    assert 'APP_VERSION = "v8.1"' in source
    assert "0️⃣ v8.0 Akıllı Orkestratör (Otomatik Yönlendirici)" in source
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

    def fail_discovery(*args, **kwargs):
        raise orchestrator.requests.ConnectionError(technical_error)

    def fail_completion(*args, **kwargs):
        raise orchestrator.requests.ConnectionError(technical_error)

    monkeypatch.setattr(orchestrator.requests, "get", fail_discovery)
    monkeypatch.setattr(orchestrator.requests, "post", fail_completion)
    result = orchestrator.orchestrate("Finans anomalisini analiz et", timeout=0.01)
    assert result["trace"][0]["status"] == "fallback"
    assert technical_error in result["trace"][0]["error"]
    assert "ConnectionError:" not in result["answer"]
    assert "RemoteDisconnected" not in result["answer"]
    assert result["trace"][0]["duration_ms"] >= 0


def test_proxy_uses_first_available_model_when_configured_model_is_missing(monkeypatch):
    class Response:
        def __init__(self, payload, status_error=None):
            self.payload = payload
            self.status_error = status_error

        def raise_for_status(self):
            if self.status_error:
                raise self.status_error

        def json(self):
            return self.payload

    monkeypatch.setattr(
        orchestrator.requests,
        "get",
        lambda *args, **kwargs: Response({"data": [{"id": "loaded/model-1"}, {"id": "loaded/model-2"}]}),
    )
    seen = []

    def post(*args, **kwargs):
        seen.append((kwargs["json"]["model"], kwargs["headers"], kwargs["timeout"], kwargs["json"]))
        if len(seen) == 1:
            return Response({}, orchestrator.requests.HTTPError("unknown model"))
        return Response({"choices": [{"message": {"content": "Yanıt hazır."}}]})

    monkeypatch.setattr(orchestrator.requests, "post", post)
    answer = orchestrator._proxy_completion("Kod üret", "kodlama", "http://127.0.0.1:8085/v1", "stale-model", 10)
    assert answer == "Yanıt hazır."
    assert [call[0] for call in seen] == ["stale-model", "loaded/model-1"]
    assert all(call[1]["Connection"] == "close" for call in seen)
    assert all(call[2] == (3.05, 120.0) for call in seen)
    assert all(900 <= call[3]["max_tokens"] <= 1200 for call in seen)


def test_proxy_connection_drop_retries_once(monkeypatch):
    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": "Tekrar deneme başarılı."}}]}

    class ModelsResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"data": [{"id": "loaded/model"}]}

    monkeypatch.setattr(orchestrator.requests, "get", lambda *args, **kwargs: ModelsResponse())
    sleeps = []
    monkeypatch.setattr(orchestrator.time, "sleep", lambda delay: sleeps.append(delay))
    calls = []

    def post(*args, **kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            raise orchestrator.requests.ConnectionError("socket closed")
        return Response()

    monkeypatch.setattr(orchestrator.requests, "post", post)
    answer = orchestrator._proxy_completion("Kod üret", "kodlama", "http://127.0.0.1:8085/v1", "loaded/model", 45)
    assert answer == "Tekrar deneme başarılı."
    assert len(calls) == 2
    assert sleeps == [0.15]


def test_hybrid_falls_back_to_cloud_and_forces_kvkk_masking(monkeypatch):
    cloud_key = "test-secret-cloud-key"
    monkeypatch.setenv("GURKAN_CLOUD_PROFILE", "groq")
    monkeypatch.setenv("GURKAN_CLOUD_BASE_URL", "https://cloud.example/v1")
    monkeypatch.setenv("GURKAN_CLOUD_API_KEY", cloud_key)
    monkeypatch.setenv("GURKAN_CLOUD_MODEL", "free-model")
    calls = []

    def fake_completion(instruction, specialist, base_url, model, timeout, api_key="", max_tokens=1050):
        calls.append((instruction, specialist, base_url, model, api_key))
        if base_url == orchestrator.LOCAL_BASE_URL:
            raise orchestrator.requests.ConnectionError("local server unavailable")
        return "Bulut yanıtı."

    monkeypatch.setattr(orchestrator, "_proxy_completion", fake_completion)
    result = orchestrator.orchestrate(
        "Python kodu üret; TCKN 10000000146 ve kişi deneme@example.com",
        provider_mode="hibrit",
        kvkk_maskele=False,
    )
    assert calls[0][2] == orchestrator.LOCAL_BASE_URL
    assert calls[1][2:] == ("https://cloud.example/v1", "free-model", cloud_key)
    assert "10000000146" not in calls[1][0]
    assert "deneme@example.com" not in calls[1][0]
    assert result["trace"][0]["provider_used"] == "bulut_api"
    assert result["trace"][0]["kvkk_maskele"] is True
    trace_text = str(result["trace"])
    assert cloud_key not in trace_text
    assert "10000000146" not in trace_text
    assert "deneme@example.com" not in trace_text


def test_qwen_requests_no_think_and_removes_think_block(monkeypatch):
    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": "Özet <think>gizli akıl yürütme</think> hazır."}}]}

    class ModelsResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"data": [{"id": "qwen/qwen3-8b"}]}

    monkeypatch.setattr(orchestrator.requests, "get", lambda *args, **kwargs: ModelsResponse())
    captured = {}

    def post(*args, **kwargs):
        captured.update(kwargs)
        return Response()

    monkeypatch.setattr(orchestrator.requests, "post", post)
    answer = orchestrator._proxy_completion(
        "Kısa yanıt ver", "kodlama", orchestrator.LOCAL_BASE_URL, "qwen/qwen3-8b", 45
    )
    assert "/no_think" in captured["json"]["messages"][1]["content"]
    assert answer == "Özet  hazır."
    assert "<think>" not in answer


def test_complete_prompt_uses_one_direct_hybrid_call(monkeypatch):
    calls = []

    def fake_completion(instruction, specialist, base_url, model, timeout, api_key="", max_tokens=1050):
        calls.append((instruction, specialist, base_url, model, timeout, max_tokens))
        return "Tek çağrı sonucu"

    monkeypatch.setattr(orchestrator, "_proxy_completion", fake_completion)
    result = orchestrator.complete_prompt("B2B SaaS notu yaz", timeout=120, max_tokens=1050)
    assert result["status"] == "ok"
    assert result["content"] == "Tek çağrı sonucu"
    assert len(calls) == 1
    assert calls[0][1] == "icerik"
    assert calls[0][4:] == (120, 1050)


def test_live_proxy_routing_e2e():
    """LM Studio açıksa gerçek qwen çağrısı; kapalıysa pytest SKIP/UNVERIFIED."""
    url = orchestrator.LOCAL_BASE_URL
    try:
        response = orchestrator.requests.get(f"{url}/models", timeout=1.5)
        response.raise_for_status()
    except orchestrator.requests.RequestException as exc:
        pytest.skip(f"UNVERIFIED: {url} erişilemiyor ({type(exc).__name__}: {exc})")
    result = orchestrator.orchestrate(
        "Python kodu için kısa bir test yaz", provider_mode="yerel", base_url=url,
        model="qwen/qwen3-8b", timeout=8,
    )
    assert result["trace"][0]["specialist"] == "kodlama"
    assert result["trace"][0]["status"] == "ok"
    assert result["trace"][0]["provider_used"] == "yerel_lmstudio"
    assert result["answer"].strip()
