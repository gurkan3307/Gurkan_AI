"""GURKAN AI v8.2 uzman görevleri, RAG bağlamı ve model yönlendirmesi."""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Any, Callable, Optional

from modules.model_router import LOCAL_BASE_URL, LOCAL_MODEL, ModelRouter, UNAVAILABLE

DEFAULT_BASE_URL = LOCAL_BASE_URL
DEFAULT_MODEL = LOCAL_MODEL

SPECIALISTS = {
    "kodlama": "Kodlama AI",
    "arastirma": "Araştırma AI",
    "icerik": "İçerik AI",
    "analiz": "Analiz AI",
}

KEYWORDS = {
    "kodlama": ("kod", "python", "debug", "hata ayık", "test yaz", "yazılım", "fonksiyon", "bug"),
    "arastirma": ("araştır", "kaynak", "rag", "bilgi bankası", "doğrula", "kanıt", "literatür"),
    "icerik": ("youtube", "sosyal medya", "içerik", "metin yaz", "b2b", "reklam", "başlık", "özet"),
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
        chosen = ["icerik"] if "rapor" in normalized else ["arastirma"]
    # Açıkça çoklu isteklerde her uzman aynı bağlamı değerlendirir; trace'te görev ayrıdır.
    parts = [p.strip(" ,;:.\n\t") for p in re.split(r"\b(?:hem|ayrıca|ve ayrıca)\b", prompt, flags=re.IGNORECASE) if p.strip(" ,;:.\n\t")]
    tasks = []
    for key in chosen:
        relevant = [part for part in parts if any(w in part.casefold() for w in KEYWORDS[key])]
        instruction = " / ".join(relevant) if len(relevant) > 1 else (relevant[0] if relevant else prompt.strip())
        tasks.append(Task(key, instruction))
    return tasks


def _task_type(task: Task) -> str:
    text = task.instruction.casefold()
    if task.specialist == "kodlama":
        return "kodlama"
    if re.search(r"\b(uzun|detaylı|ayrıntılı|kapsamlı)\s+(?:\w+\s+){0,2}rapor", text):
        return "uzun_rapor"
    if task.specialist == "icerik" and "özet" in text:
        return "hizli_ozet"
    return "analiz" if task.specialist == "analiz" else "genel"


def _research_context(instruction: str) -> str:
    try:
        from modules.uzman_ajanlar import bilgi_bankasi_sor

        context = bilgi_bankasi_sor(instruction)
        if context and "RAG yanıt bulunamadı" not in str(context):
            return f"Bilgi bankası/RAG bağlamı:\n{context}"
    except Exception:
        pass
    return "RAG sonucu bulunamadı. Kaynak doğrulaması yapılamadığını yanıtta açıkça belirt."


def _run_task(
    router: ModelRouter, task: Task, timeout: float | None, max_tokens: int | None,
    llm_call: Callable[[str, str], str] | None = None,
) -> dict[str, Any]:
    system = f"{SPECIALISTS[task.specialist]} uzmanı olarak Türkçe yanıtla. Kaynak uydurma."
    instruction = task.instruction
    if task.specialist == "arastirma" and llm_call is None:
        system += " Yalnızca verilen RAG bağlamındaki kaynakları doğrulanmış say."
        instruction += "\n\n" + _research_context(router.prepare_text(instruction))
    return router.complete(
        instruction, _task_type(task), system=system, timeout=timeout, max_tokens=max_tokens,
        llm_call=(lambda text: llm_call(text, task.specialist)) if llm_call else None,
    )


def execute_task(
    task: Task,
    *,
    provider_mode: str = "hibrit",
    base_url: Optional[str] = None,
    model: Optional[str] = None,
    timeout: float | None = None,
    max_tokens: int | None = None,
    llm_call: Optional[Callable[[str, str], str]] = None,
    secrets: tuple[str, ...] = (),
) -> tuple[str, str, Optional[str], str]:
    """Önceki çağıranlar için dört alanlı dönüş biçimini korur."""
    router = ModelRouter(provider_mode=provider_mode, base_url=base_url, model=model, secrets=secrets)
    result = _run_task(router, task, timeout, max_tokens, llm_call)
    return result["content"] or result["error"], result["status"], result["error"], result["provider_used"]


def review_and_synthesize(results: list[dict[str, Any]]) -> str:
    """Başarısız görevleri yanıt veya doğrulanmış kaynak gibi sunma."""
    if not results:
        return "İstek için görev oluşturulamadı."
    if all(item["status"] != "ok" for item in results):
        return results[0]["output"] or UNAVAILABLE
    return "\n\n".join(
        f"## {SPECIALISTS[item['specialist']]}\n{item['output'].strip()}" for item in results
    )


def complete_prompt(
    prompt: str,
    *,
    provider_mode: str = "hibrit",
    kvkk_maskele: bool = True,
    timeout: float | None = None,
    max_tokens: int | None = None,
) -> dict[str, Any]:
    """İçerik üretimi için uzmanlara bölmeden tek bir yönlendirme yap."""
    router = ModelRouter(provider_mode=provider_mode, kvkk_maskele=kvkk_maskele)
    return _run_task(router, Task("icerik", prompt), timeout, max_tokens)


def orchestrate(
    prompt: str,
    *,
    base_url: Optional[str] = None,
    model: Optional[str] = None,
    timeout: float | None = None,
    max_tokens: int | None = None,
    llm_call: Optional[Callable[[str, str], str]] = None,
    kvkk_maskele: bool = False,
    provider_mode: str = "hibrit",
) -> dict[str, Any]:
    """Her alt görevin model denemelerini ve gecikmesini trace içinde döndür."""
    router = ModelRouter(provider_mode=provider_mode, base_url=base_url, model=model,
                         kvkk_maskele=kvkk_maskele)
    tasks = route_request(router.prepare_text(prompt))
    outputs, trace = [], []
    for index, task in enumerate(tasks, start=1):
        started = time.perf_counter()
        result = _run_task(router, task, timeout, max_tokens, llm_call)
        output = result.pop("content") or result["error"]
        outputs.append({"specialist": task.specialist, "output": output, "status": result["status"]})
        trace.append({
            "task_id": f"task_{index}", "specialist": task.specialist,
            "instruction": task.instruction,
            "duration_ms": round((time.perf_counter() - started) * 1000, 3),
            **result,
        })
    return {"answer": review_and_synthesize(outputs), "tasks": outputs, "trace": trace}


def model_summary(trace: list[dict[str, Any]]) -> str:
    """Hub için yinelenen sağlayıcı ve model çiftlerini tek satırda topla."""
    labels = {"yerel_lmstudio": "LM Studio", "bulut_api": "Bulut API", "proxy_8085": "Yerel 8085"}
    models = dict.fromkeys(
        f"{labels.get(item['provider_used'], item['provider_used'])} / {item['model_used']}"
        for item in trace if item.get("model_used") and item.get("provider_used")
    )
    fallback = "denendi" if any(item.get("fallback_triggered") for item in trace) else "denenmedi"
    return f"Sağlayıcı ve model · {', '.join(models) or 'Yanıt alınamadı'} · Yedek {fallback}"


def main() -> None:
    """Komut satırından basit kullanım."""
    prompt = input("GURKAN AI isteği: ").strip()
    result = orchestrate(prompt)
    print(result["answer"])
    print("TRACE:", result["trace"])


if __name__ == "__main__":
    main()
