"""Görev profilleri ve OpenAI uyumlu model çağrıları için tek yönlendirici."""
from __future__ import annotations

import math
import os
import re
import time
from dataclasses import dataclass, field, replace
from typing import Any, Callable
from urllib.parse import urlsplit

import requests

from modules import kvkk_uyum

LOCAL_BASE_URL = "http://127.0.0.1:1234/v1"
LOCAL_MODEL = "qwen/qwen3-8b"
PROXY_8085_BASE_URL = "http://127.0.0.1:8085/v1"
CLOUD_PROFILES = {
    "groq": "https://api.groq.com/openai/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "openrouter": "https://openrouter.ai/api/v1",
}
UNAVAILABLE = "Modelden yanıt alınamadı. Lütfen biraz sonra tekrar deneyin."


@dataclass(frozen=True)
class ModelProfile:
    provider: str = "yerel_lmstudio"
    base_url: str = LOCAL_BASE_URL
    model: str = LOCAL_MODEL
    api_key: str = field(default="", repr=False)

    @property
    def local(self) -> bool:
        # Sağlayıcı etiketi tek başına bir adresi yerel yapmaz.
        try:
            url = urlsplit(self.base_url)
        except ValueError:
            return False
        return (
            self.provider in {"yerel_lmstudio", "proxy_8085"}
            and url.scheme in {"http", "https"}
            and url.hostname in {"127.0.0.1", "localhost", "::1"}
            and url.username is None and "\\" not in self.base_url
        )


@dataclass(frozen=True)
class TaskProfile:
    temperature: float
    timeout: float
    max_tokens: int
    model: str = LOCAL_MODEL


TASK_PROFILES = {
    "kodlama": TaskProfile(0.1, 180, 2048),
    "analiz": TaskProfile(0.2, 150, 1600),
    "hizli_ozet": TaskProfile(0.2, 60, 384),
    "uzun_rapor": TaskProfile(0.3, 240, 4096),
    "genel": TaskProfile(0.3, 120, 1050),
}


def _cloud_profile() -> ModelProfile:
    name = os.getenv("GURKAN_CLOUD_PROFILE", "groq").strip().lower()
    url = os.getenv("GURKAN_CLOUD_BASE_URL", "").strip() or CLOUD_PROFILES.get(name, "")
    return ModelProfile("bulut_api", url, os.getenv("GURKAN_CLOUD_MODEL", "").strip(),
                        os.getenv("GURKAN_CLOUD_API_KEY", "").strip())


def _alternative_model(profile: ModelProfile) -> str | None:
    """Yalnızca yerel sunucu modeli tanımadığında bir alternatif ara."""
    try:
        response = requests.get(
            f"{profile.base_url.rstrip('/')}/models", timeout=(1.5, 2.5),
            headers={"Connection": "close"}, allow_redirects=False,
        )
        response.raise_for_status()
        for item in response.json()["data"]:
            model = item.get("id")
            if isinstance(model, str) and model.strip() and model != profile.model:
                return model
    except (requests.RequestException, AttributeError, KeyError, TypeError, ValueError):
        pass
    return None


def _request(profile: ModelProfile, settings: TaskProfile, system: str, prompt: str) -> str:
    headers = {"Connection": "close", "Content-Type": "application/json"}
    if profile.api_key:
        headers["Authorization"] = f"Bearer {profile.api_key}"
    response = requests.post(
        f"{profile.base_url.rstrip('/')}/chat/completions",
        headers=headers, timeout=(3.05, settings.timeout), allow_redirects=False,
        json={
            "model": profile.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "temperature": settings.temperature, "max_tokens": settings.max_tokens,
        },
    )
    if not 200 <= response.status_code < 300:
        raise requests.HTTPError(response=response)
    return response.json()["choices"][0]["message"]["content"]


def _attempt(
    profile: ModelProfile, settings: TaskProfile, system: str, prompt: str,
    llm_call: Callable[[str], str] | None,
) -> tuple[str, str]:
    """Ham HTTP hata metni, gövde veya başlıkları telemetriye taşıma."""
    if "qwen" in profile.model.casefold() and not prompt.startswith("/no_think"):
        prompt = f"/no_think\n{prompt}"
    try:
        raw = llm_call(prompt) if llm_call else _request(profile, settings, system, prompt)
        if not isinstance(raw, str):
            return "empty", ""
        text = re.sub(r"<think>.*?(?:</think>|\Z)", "", raw, flags=re.I | re.S).strip()
        return ("ok", text) if text else ("empty", "")
    except requests.HTTPError as exc:
        code = getattr(exc.response, "status_code", None)
        return (f"http_{code}" if isinstance(code, int) else "http_error"), ""
    except (requests.Timeout, TimeoutError):
        return "timeout", ""
    except (requests.ConnectionError, ConnectionError):
        return "connection_error", ""
    except (ValueError, KeyError, IndexError, TypeError):
        return "invalid_response", ""
    except Exception:
        return "error", ""


class ModelRouter:
    """Hibritte yalnızca yapılandırılmış bir yedek kullanılır. Yerel mod buluta geçmez."""

    def __init__(
        self, *, provider_mode: str = "hibrit", base_url: str | None = None,
        model: str | None = None, fallback_profile: ModelProfile | None = None,
        kvkk_maskele: bool = False, secrets: tuple[str, ...] = (),
    ):
        if provider_mode not in {"hibrit", "yerel", "bulut", "proxy_8085"}:
            raise ValueError("provider_mode hibrit, yerel, bulut veya proxy_8085 olmalıdır.")
        cloud = _cloud_profile()
        self.fallback = None
        if provider_mode == "bulut":
            self.primary = cloud
        elif provider_mode == "proxy_8085":
            self.primary = ModelProfile(provider_mode, base_url or PROXY_8085_BASE_URL, model or LOCAL_MODEL)
        else:
            self.primary = ModelProfile(base_url=base_url or LOCAL_BASE_URL, model=model or LOCAL_MODEL)
            if provider_mode == "hibrit":
                self.fallback = fallback_profile
                if not self.fallback and cloud.api_key and cloud.model and cloud.base_url:
                    self.fallback = cloud
        self._model_override = model if provider_mode != "bulut" else None
        self._secrets = (*secrets, cloud.api_key, self.fallback.api_key if self.fallback else "")
        self.mask = bool(kvkk_maskele or not self.primary.local
                         or (self.fallback and not self.fallback.local)
                         or (provider_mode == "hibrit" and cloud.api_key))

    def _redact(self, text: str) -> str:
        for key in self._secrets:
            if key:
                text = text.replace(key, "[REDACTED]")
        return text

    def prepare_text(self, text: str) -> str:
        text = self._redact(text)
        return kvkk_uyum.maskele(text)[0] if self.mask else text

    def select_profile(self, task_type: str) -> TaskProfile:
        """Yerel model, örneğin GURKAN_MODEL_KODLAMA ile göreve özel seçilebilir."""
        task_type = task_type if task_type in TASK_PROFILES else "genel"
        profile = TASK_PROFILES[task_type]
        model = self.primary.model
        if self.primary.provider == "yerel_lmstudio" and not self._model_override:
            model = os.getenv(f"GURKAN_MODEL_{task_type.upper()}", "").strip() or profile.model
        try:
            timeout = float(os.getenv("GURKAN_AI_TIMEOUT") or profile.timeout)
        except ValueError:
            timeout = profile.timeout
        if not math.isfinite(timeout) or timeout <= 0:
            timeout = profile.timeout
        return replace(profile, model=model, timeout=timeout)

    def complete(
        self, prompt: str, task_type: str = "genel", *, system: str = "Türkçe yanıtla. Kaynak uydurma.",
        timeout: float | None = None, max_tokens: int | None = None,
        llm_call: Callable[[str], str] | None = None,
    ) -> dict[str, Any]:
        """Her model denemesini yalnızca güvenli alanlarla kaydet."""
        started = time.perf_counter()
        task_type = task_type if task_type in TASK_PROFILES else "genel"
        settings = self.select_profile(task_type)
        settings = replace(settings, timeout=timeout or settings.timeout,
                           max_tokens=max_tokens or settings.max_tokens)
        primary = replace(self.primary, model=settings.model)
        attempts = []
        result = {
            "task_type": task_type, "provider_used": "fallback", "model_used": None,
            "fallback_triggered": False, "attempts": attempts, "kvkk_maskele": self.mask,
            "status": "fallback", "content": None, "error": UNAVAILABLE,
        }
        if not primary.base_url or not primary.model or (primary.provider == "bulut_api" and not primary.api_key):
            result["error"] = "Bulut sağlayıcısının bağlantı ayarları eksik."
        else:
            # RAG bağlamı eklendikten sonra gönderilecek son metni de maskele.
            prompt, system = self.prepare_text(prompt), self.prepare_text(system)
            profile = primary
            while True:
                status, text = _attempt(profile, settings, system, prompt, llm_call)
                attempt = {"provider": self._redact(profile.provider),
                           "model": self._redact(profile.model), "status": status}
                attempts.append(attempt)
                if status == "ok":
                    result.update(status="ok", content=self._redact(text), error=None,
                                  provider_used=attempt["provider"], model_used=attempt["model"])
                    break
                if llm_call or profile is self.fallback:
                    break
                if status in {"http_400", "http_404"} and primary.local and len(attempts) == 1:
                    alternative = _alternative_model(primary)
                    if alternative:
                        profile = replace(primary, model=alternative)
                        result["fallback_triggered"] = True
                        continue
                retryable = status in {"timeout", "connection_error", "empty", "invalid_response", "http_error"}
                if self.fallback and (retryable or re.fullmatch(r"http_5[0-9]{2}", status)):
                    profile = self.fallback
                    result["fallback_triggered"] = True
                elif status == "connection_error" and primary.local and len(attempts) == 1:
                    time.sleep(0.15)  # Yedeksiz yerel bağlantı için tek tekrar.
                else:
                    break
        result["latency_ms"] = round((time.perf_counter() - started) * 1000, 3)
        return result
