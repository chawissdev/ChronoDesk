"""One place to create the chat model and the embedding model.

Every feature gets its models from here, so switching model or provider
is a change in .env only (LLM_MODEL, EMBED_MODEL, OLLAMA_BASE_URL).
"""

from functools import lru_cache

from langchain_ollama import ChatOllama, OllamaEmbeddings

from chronodesk_backend.config import EMBED_MODEL, LLM_MODEL, OLLAMA_API_KEY, OLLAMA_BASE_URL


def _client_kwargs() -> dict:
    if OLLAMA_API_KEY:
        return {"headers": {"Authorization": f"Bearer {OLLAMA_API_KEY}"}}
    return {}


def get_chat_model(
    *, model: str | None = None, temperature: float = 0.2, think: bool | None = False
) -> ChatOllama:
    """Chat model (LLM_MODEL unless `model` is given).

    think=False turns off the model's long reasoning step, which is faster for
    simple jobs such as tagging news. Use think=None for models without a
    reasoning mode, such as the translation model."""
    return ChatOllama(
        model=model or LLM_MODEL,
        base_url=OLLAMA_BASE_URL,
        temperature=temperature,
        reasoning=think,
        client_kwargs=_client_kwargs(),
    )


def ollama_available() -> bool:
    """True if the Ollama server answers. Lets jobs skip quietly when it is off."""
    import httpx

    try:
        httpx.get(
            f"{OLLAMA_BASE_URL}/api/version", headers=_client_kwargs().get("headers"), timeout=3
        ).raise_for_status()
        return True
    except httpx.HTTPError:
        return False


@lru_cache
def get_embeddings() -> OllamaEmbeddings:
    return OllamaEmbeddings(
        model=EMBED_MODEL, base_url=OLLAMA_BASE_URL, client_kwargs=_client_kwargs()
    )


def check() -> None:
    """Smoke test: uv run python -m chronodesk_backend.llm"""
    import time

    t = time.perf_counter()
    reply = get_chat_model().invoke("Reply in one short sentence: what is Bitcoin?")
    print(f"chat  [{LLM_MODEL}] {time.perf_counter() - t:.1f}s -> {reply.content.strip()}")

    t = time.perf_counter()
    vec = get_embeddings().embed_query("Bitcoin ETF inflows rise")
    print(f"embed [{EMBED_MODEL}] {time.perf_counter() - t:.1f}s -> {len(vec)} dimensions")


if __name__ == "__main__":
    check()
