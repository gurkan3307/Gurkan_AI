"""GURKAN AI Core v7.5.0 - sağlayıcıdan bağımsız AI bağlantı katmanı.

Bu ilk sürüm LM Studio/OpenAI uyumlu API'yi tek noktadan yönetir.
Failover henüz etkin değildir; sonraki sürümlerde provider registry ve task state eklenecektir.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from typing import Any


@dataclass(frozen=True)
class AIConfig:
    provider: str = "lm_studio"
    base_url: str = "http://127.0.0.1:1234/v1"
    model: str = "qwen/qwen3-8b"
    api_key: str = "lm-studio"
    timeout_seconds: float = 90.0


def get_ai_config() -> AIConfig:
    """AI bağlantı ayarlarını ortam değişkenlerinden okur; güvenli varsayılan LM Studio'dur."""
    return AIConfig(
        provider=os.getenv("GURKAN_AI_PROVIDER", "lm_studio").strip().lower(),
        base_url=os.getenv("GURKAN_AI_BASE_URL", "http://127.0.0.1:1234/v1").strip().rstrip("/"),
        model=os.getenv("GURKAN_AI_MODEL", "qwen/qwen3-8b").strip(),
        api_key=os.getenv("GURKAN_AI_API_KEY", "lm-studio"),
        timeout_seconds=float(os.getenv("GURKAN_AI_TIMEOUT", "90")),
    )


@lru_cache(maxsize=1)
def get_ai_client():
    """Tekil OpenAI-uyumlu istemci. Model sağlayıcısı uygulama modüllerinden soyutlanır."""
    cfg = get_ai_config()
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError("openai paketi kurulu değil. Etkin sanal ortamda: python -m pip install openai") from exc
    return OpenAI(
        base_url=cfg.base_url,
        api_key=cfg.api_key,
        timeout=cfg.timeout_seconds,
        max_retries=0,
    )


def get_model_name() -> str:
    return get_ai_config().model


def get_provider_status(timeout: float = 1.5) -> dict[str, Any]:
    """Yalnızca yapılandırılmış sağlayıcının /models uç noktasını kontrol eder."""
    import json
    import urllib.request
    cfg = get_ai_config()
    url = f"{cfg.base_url}/models"
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
        models = payload.get("data", []) if isinstance(payload, dict) else []
        names = [str(x.get("id", "Bilinmeyen model")) for x in models if isinstance(x, dict)]
        return {"bagli": True, "durum": "Bağlı", "provider": cfg.provider,
                "model_sayisi": len(names), "modeller": names, "hata": None}
    except Exception as exc:
        return {"bagli": False, "durum": "Bağlantı yok", "provider": cfg.provider,
                "model_sayisi": 0, "modeller": [], "hata": str(exc)}
