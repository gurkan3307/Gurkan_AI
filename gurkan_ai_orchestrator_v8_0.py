"""GURKAN AI v8.0: dört uzman kol için hafif orkestratör çekirdeği.

Varsayılan olarak proje içi OpenAI uyumlu proxy'ye bağlanır. Yönlendirme ve
fallback mantığı proxy olmadan da çalışır; trace her çağrıda döndürülür.
"""
from __future__ import annotations

import os
import re
import time
from http.client import RemoteDisconnected
from dataclasses import dataclass
from typing import Any, Callable, Optional

import requests


LOCAL_BASE_URL = "http://127.0.0.1:1234/v1"
LOCAL_MODEL = "qwen/qwen3-8b"
PROXY_8085_BASE_URL = "http://127.0.0.1:8085/v1"
CLOUD_PROFILES = {
    "groq": "https://api.groq.com/openai/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/",
    "openrouter": "https://openrouter.ai/api/v1",
}
# Kept for callers from the previous v8.0 iteration; 8085 is only used by explicit mode.
DEFAULT_BASE_URL = PROXY_8085_BASE_URL
DEFAULT_MODEL = LOCAL_MODEL
DEFAULT_TIMEOUT = max(120.0, float(os.getenv("GURKAN_AI_TIMEOUT", "120")))
MODEL_DISCOVERY_TIMEOUT = (1.5, 2.5)
MODEL_READ_TIMEOUT = 120.0

SPECIALISTS = {
    "kodlama": "Kodlama AI",
    "arastirma": "Araştırma AI",
    "icerik": "İçerik AI",
    "analiz": "Analiz AI",
}

KEYWORDS = {
    "kodlama": ("kod", "python", "debug", "hata ayık", "test yaz", "yazılım", "fonksiyon", "bug"),
    "arastirma": ("araştır", "kaynak", "rag", "bilgi bankası", "doğrula", "kanıt", "literatür"),
    "icerik": ("youtube", "sosyal medya", "içerik", "metin yaz", "b2b", "reklam", "başlık", "özet yaz", "yönetici özeti"),
    "analiz": ("finans", "anomali", "sözleşme", "fatura", "stok", "rakip", "analiz", "muhasebe"),
}


@dataclass
class Task:
    specialist: str
    instruction: str


def route_request(prompt: str) -> list[Task]:
    """İsteği anahtar kelimelerle bir veya daha fazla uzman görevine ayırır."""
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("İstek boş olamaz.")
    normalized = prompt.casefold()
    chosen = [key for key, words in KEYWORDS.items() if any(word in normalized for word in words)]
    if not chosen:
        chosen = ["arastirma"]
    # Açıkça çoklu isteklerde her uzman aynı bağlamı değerlendirir; trace'te görev ayrıdır.
    parts = [p.strip(" ,;:.\n\t") for p in re.split(r"\b(?:hem|ayrıca|ve ayrıca)\b", prompt, flags=re.IGNORECASE) if p.strip(" ,;:.\n\t")]
    tasks = []
    for key in chosen:
        relevant = [part for part in parts if any(w in part.casefold() for w in KEYWORDS[key])]
        instruction = " / ".join(relevant) if len(relevant) > 1 else (relevant[0] if relevant else prompt.strip())
        tasks.append(Task(key, instruction))
    return tasks


def _available_models(base_url: str, api_key: str = "") -> list[str]:
    """Kısa timeout ile proxy model listesini okur; hata varsa boş liste döndürür."""
    try:
        headers = {"Connection": "close", "Accept": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        response = requests.get(
            f"{base_url.rstrip('/')}/models",
            headers=headers,
            timeout=MODEL_DISCOVERY_TIMEOUT,
        )
        response.raise_for_status()
        data = response.json().get("data", [])
        return [item["id"] for item in data if isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"]]
    except (requests.RequestException, AttributeError, TypeError, ValueError):
        return []


def _cloud_settings() -> tuple[str, str, str, str]:
    """Resolve cloud profile and credentials from environment without exposing the key."""
    profile = os.getenv("GURKAN_CLOUD_PROFILE", "groq").strip().lower()
    base_url = os.getenv("GURKAN_CLOUD_BASE_URL", "").strip().rstrip("/")
    if not base_url:
        base_url = CLOUD_PROFILES.get(profile, "").rstrip("/")
    api_key = os.getenv("GURKAN_CLOUD_API_KEY", "").strip()
    model = os.getenv("GURKAN_CLOUD_MODEL", "").strip()
    return profile, base_url, api_key, model


def _redact_secret(text: str, secrets: tuple[str, ...] | list[str]) -> str:
    safe = str(text)
    for secret in secrets:
        if secret:
            safe = safe.replace(secret, "[REDACTED]")
    return safe


def _exception_detail(exc: Exception, secrets: tuple[str, ...] | list[str] = ()) -> str:
    return _redact_secret(f"{type(exc).__name__}: {exc}", secrets)


def _clean_model_text(text: str) -> str:
    """Remove Qwen-style private reasoning blocks from visible model output."""
    return re.sub(r"<think>.*?</think>", "", str(text), flags=re.IGNORECASE | re.DOTALL).strip()


def _proxy_completion(
    instruction: str,
    specialist: str,
    base_url: str,
    model: str,
    timeout: float,
    api_key: str = "",
    max_tokens: int = 1050,
) -> str:
    """OpenAI uyumlu proxy'yi model keşfi, tek retry ve bir model fallback'iyle çağırır."""
    user_content = instruction
    system_content = f"{SPECIALISTS[specialist]} uzmanı olarak Türkçe yanıtla. Kaynak uydurma."
    if specialist == "arastirma":
        try:
            from modules.uzman_ajanlar import bilgi_bankasi_sor

            context = bilgi_bankasi_sor(instruction)
            if not context or "RAG yanıt bulunamadı" in str(context):
                context = "RAG sonucu bulunamadı; kaynak doğrulaması yapılamadı. Bunu yanıtta açıkça belirt."
            else:
                context = f"Bilgi bankası/RAG bağlamı:\n{context}"
        except Exception as exc:
            context = (
                "Bilgi bankası/RAG erişilemedi; kaynak doğrulaması yapılamadı. "
                f"Bunu yanıtta açıkça belirt (bağlantı ayrıntısı: {type(exc).__name__})."
            )
        system_content += " Kaynak doğrulamasını yalnızca verilen RAG bağlamına göre yap; bağlam yoksa doğrulanmadığını bildir."
        user_content = f"{instruction}\n\n{context}"
    models = _available_models(base_url, api_key=api_key)
    candidates = [model]
    if models:
        first_alternative = next((item for item in models if item != model), None)
        candidates = [model] + ([first_alternative] if first_alternative else [])

    request_url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {"Connection": "close", "Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    body = {
        "messages": [
            {"role": "system", "content": system_content},
            {"role": "user", "content": user_content},
        ],
        "temperature": 0.3,
        "max_tokens": max(100, min(int(max_tokens), 1200)),
    }
    transport_retried = False
    last_model_error: Optional[Exception] = None
    for candidate in candidates:
        body["model"] = candidate
        candidate_content = user_content
        if candidate.casefold().endswith("qwen3-8b"):
            candidate_content = f"/no_think\n{candidate_content}"
        body["messages"][1]["content"] = candidate_content
        try:
            response = requests.post(
                request_url,
                headers=headers,
                json=body,
                timeout=(3.05, max(MODEL_READ_TIMEOUT, timeout)),
            )
            response.raise_for_status()
            payload = response.json()
            return _clean_model_text(payload["choices"][0]["message"]["content"])
        except (requests.ConnectionError, RemoteDisconnected):
            if transport_retried:
                raise
            transport_retried = True
            time.sleep(0.15)
            response = requests.post(
                request_url,
                headers=headers,
                json=body,
                timeout=(3.05, max(MODEL_READ_TIMEOUT, timeout)),
            )
            response.raise_for_status()
            payload = response.json()
            return _clean_model_text(payload["choices"][0]["message"]["content"])
        except requests.HTTPError as exc:
            last_model_error = exc
            if candidate == candidates[-1]:
                raise
    if last_model_error is not None:
        raise last_model_error
    raise RuntimeError("Proxy kullanılabilir model döndürmedi.")


def _fallback(task: Task, error: str = "") -> str:
    """Proxy yokken teknik ayrıntı sızdırmayan, göreve uygun bir çıktı üretir."""
    labels = {
        "kodlama": "Proxy'den model yanıtı alınamadı. Kodlama isteği kaydedildi: ",
        "arastirma": "Araştırma yanıtı alınamadı; kaynaklar doğrulanmadı. Sorgu: ",
        "icerik": "İçerik modeli yanıt vermedi. Brief: ",
        "analiz": "Analiz modeli yanıt vermedi. İstek: ",
    }
    return f"{labels[task.specialist]}{task.instruction}"


def execute_task(
    task: Task,
    *,
    provider_mode: str = "hibrit",
    base_url: Optional[str] = None,
    model: Optional[str] = None,
    timeout: float = DEFAULT_TIMEOUT,
    max_tokens: int = 1050,
    llm_call: Optional[Callable[[str, str], str]] = None,
    secrets: tuple[str, ...] = (),
) -> tuple[str, str, Optional[str], str]:
    """Execute local, cloud, hybrid, or explicitly selected legacy proxy mode."""
    try:
        if llm_call is not None:
            answer = llm_call(task.instruction, task.specialist)
            provider_used = {
                "hibrit": "yerel_lmstudio", "yerel": "yerel_lmstudio",
                "bulut": "bulut_api", "proxy_8085": "proxy_8085",
            }.get(provider_mode, "fallback")
            if not answer:
                raise ValueError("Model boş yanıt döndürdü.")
            return _clean_model_text(answer), "ok", None, provider_used

        selected_model = model or LOCAL_MODEL
        if provider_mode == "yerel":
            answer = _proxy_completion(task.instruction, task.specialist, base_url or LOCAL_BASE_URL, selected_model, timeout, max_tokens=max_tokens)
            return answer, "ok", None, "yerel_lmstudio"
        if provider_mode == "proxy_8085":
            answer = _proxy_completion(task.instruction, task.specialist, base_url or PROXY_8085_BASE_URL, selected_model, timeout, max_tokens=max_tokens)
            return answer, "ok", None, "proxy_8085"

        profile, cloud_url, cloud_key, cloud_model = _cloud_settings()
        if provider_mode == "bulut":
            if not cloud_key:
                raise RuntimeError("Bulut API anahtarı tanımlı değil (GURKAN_CLOUD_API_KEY).")
            if not cloud_url or not cloud_model:
                raise RuntimeError("Bulut URL/model ayarı eksik; GURKAN_CLOUD_BASE_URL ve GURKAN_CLOUD_MODEL ayarlayın.")
            answer = _proxy_completion(task.instruction, task.specialist, cloud_url, cloud_model, timeout, api_key=cloud_key, max_tokens=max_tokens)
            return answer, "ok", None, "bulut_api"
        if provider_mode != "hibrit":
            raise ValueError(f"Desteklenmeyen provider_mode: {provider_mode}")

        try:
            answer = _proxy_completion(task.instruction, task.specialist, base_url or LOCAL_BASE_URL, selected_model, timeout, max_tokens=max_tokens)
            return answer, "ok", None, "yerel_lmstudio"
        except Exception as local_exc:
            if not cloud_key:
                raise local_exc
            if not cloud_url or not cloud_model:
                raise RuntimeError("Yerel LM Studio başarısız; bulut URL/model ayarı eksik.") from local_exc
            try:
                answer = _proxy_completion(task.instruction, task.specialist, cloud_url, cloud_model, timeout, api_key=cloud_key, max_tokens=max_tokens)
                return answer, "ok", None, "bulut_api"
            except Exception as cloud_exc:
                raise RuntimeError(
                    f"Yerel LM Studio başarısız ({_exception_detail(local_exc, secrets)}); "
                    f"bulut API başarısız ({_exception_detail(cloud_exc, secrets)})."
                ) from cloud_exc
    except Exception as exc:
        message = _exception_detail(exc, secrets)
        return _fallback(task), "fallback", message, "fallback"


def review_and_synthesize(results: list[dict[str, Any]]) -> str:
    """Uzman yanıtlarını eksik/erişilemeyen kaynakları belirterek birleştirir."""
    sections = []
    for result in results:
        status_note = " (fallback; model yanıtı alınamadı)" if result["status"] == "fallback" else ""
        sections.append(f"## {SPECIALISTS[result['specialist']]}{status_note}\n{result['output'].strip()}")
    if not sections:
        return "İstek için görev oluşturulamadı."
    return "\n\n".join(sections)


def complete_prompt(
    prompt: str,
    *,
    provider_mode: str = "hibrit",
    kvkk_maskele: bool = True,
    timeout: float = DEFAULT_TIMEOUT,
    max_tokens: int = 1050,
) -> dict[str, Any]:
    """Send one direct content request without routing it through multiple specialists."""
    mode = provider_mode
    _, _, cloud_key, _ = _cloud_settings()
    force_mask = mode == "bulut" or (mode == "hibrit" and bool(cloud_key))
    effective_mask = bool(kvkk_maskele or force_mask)
    safe_prompt = prompt
    if effective_mask:
        from modules.kvkk_uyum import maskele

        safe_prompt, _ = maskele(prompt)
    secrets = (cloud_key,) if cloud_key else ()
    safe_prompt = _redact_secret(safe_prompt, secrets)
    output, status, error, provider_used = execute_task(
        Task("icerik", safe_prompt), provider_mode=mode, timeout=timeout,
        max_tokens=max_tokens, secrets=secrets,
    )
    return {
        "content": output if status == "ok" else None,
        "status": status,
        "provider_used": provider_used,
        "error": _redact_secret(error or "", secrets) or None,
        "kvkk_maskele": effective_mask,
    }


def orchestrate(
    prompt: str,
    *,
    base_url: Optional[str] = None,
    model: Optional[str] = None,
    timeout: float = DEFAULT_TIMEOUT,
    max_tokens: int = 1050,
    llm_call: Optional[Callable[[str, str], str]] = None,
    kvkk_maskele: bool = False,
    provider_mode: str = "hibrit",
) -> dict[str, Any]:
    """Run the selected provider mode and keep provider/key metadata safe in trace."""
    if provider_mode not in {"hibrit", "yerel", "bulut", "proxy_8085"}:
        raise ValueError("provider_mode hibrit, yerel, bulut veya proxy_8085 olmalıdır.")
    _, _, cloud_key, _ = _cloud_settings()
    force_mask = provider_mode == "bulut" or (provider_mode == "hibrit" and bool(cloud_key))
    effective_kvkk_maskele = bool(kvkk_maskele or force_mask)
    secrets = (cloud_key,) if cloud_key else ()
    safe_prompt = prompt
    if effective_kvkk_maskele:
        from modules.kvkk_uyum import maskele

        safe_prompt, _private_mapping = maskele(prompt)
    safe_prompt = _redact_secret(safe_prompt, secrets)
    tasks = route_request(safe_prompt)
    outputs: list[dict[str, Any]] = []
    trace: list[dict[str, Any]] = []
    for index, task in enumerate(tasks, start=1):
        started = time.perf_counter()
        output, status, error, provider_used = execute_task(
            task,
            provider_mode=provider_mode,
            base_url=base_url,
            model=model,
            timeout=timeout,
            max_tokens=max_tokens,
            llm_call=llm_call,
            secrets=secrets,
        )
        trace_error = error
        if effective_kvkk_maskele and trace_error:
            from modules.kvkk_uyum import maskele

            trace_error = maskele(trace_error)[0]
        trace_error = _redact_secret(trace_error or "", secrets) or None
        elapsed_ms = round((time.perf_counter() - started) * 1000, 3)
        outputs.append({"specialist": task.specialist, "output": output, "status": status})
        trace.append({
            "task_id": f"task_{index}", "specialist": task.specialist,
            "instruction": task.instruction, "status": status,
            "duration_ms": elapsed_ms, "error": trace_error,
            "provider_used": provider_used, "kvkk_maskele": effective_kvkk_maskele,
        })
    return {"answer": review_and_synthesize(outputs), "tasks": outputs, "trace": trace}


def main() -> None:
    """Komut satırından basit kullanım."""
    prompt = input("GURKAN AI isteği: ").strip()
    result = orchestrate(prompt)
    print(result["answer"])
    print("TRACE:", result["trace"])


if __name__ == "__main__":
    main()
