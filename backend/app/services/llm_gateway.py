"""
Passerelle LLM unique — LiteLLM.
BNF7 : changement de fournisseur par configuration.
Couche 4 de l'architecture.
"""
from __future__ import annotations

import time
from typing import AsyncIterator, Optional

import structlog

from app.core.config import settings

log = structlog.get_logger()


class LLMGateway:
    """
    Point d'accès unique aux LLM.
    Supports free-first Gemini/OpenRouter, optional paid APIs, and local Ollama.
    """

    def __init__(self):
        self._check_configuration()

    def _check_configuration(self):
        if not settings.has_llm:
            log.warning(
                "LLM_NOT_CONFIGURED",
                message="Aucun fournisseur LLM n'est configuré. Les fonctionnalités IA sont désactivées.",
                hint="Configure GEMINI_API_KEY or OPENROUTER_API_KEY for the free-first route, or enable local Ollama in .env",
            )

    async def complete_fast(
        self,
        prompt: str,
        max_tokens: int = 300,
        temperature: float = 0.0,
    ) -> str:
        """
        Appel au LLM rapide (T1, T2 — routage).
        Uses the first configured provider in the fast-model order.
        """
        return await self._complete(
            model=settings.active_fast_model,
            prompt=prompt,
            max_tokens=max_tokens,
            temperature=temperature,
            task="fast",
        )

    async def complete_main(
        self,
        prompt: str,
        max_tokens: int = 800,
        temperature: float = 0.3,
    ) -> str:
        """
        Appel au LLM principal (T4–T8 — tâches complexes).
        Uses the first configured provider in the main-model order.
        """
        return await self._complete(
            model=settings.active_llm_model,
            prompt=prompt,
            max_tokens=max_tokens,
            temperature=temperature,
            task="main",
        )

    async def stream_main(
        self,
        prompt: str,
        max_tokens: int = 1000,
        temperature: float = 0.3,
    ) -> AsyncIterator[str]:
        """
        Streaming SSE avec le LLM principal. BNF2 : < 5 secondes.
        """
        candidates = self._expand_candidates(settings.llm_candidates("main"), task="main")
        if not candidates:
            yield self._llm_unavailable_message()
            return

        import litellm

        self._set_litellm_keys()
        self._configure_langfuse(litellm)
        last_error: Optional[Exception] = None
        for provider, model in candidates:
            start = time.time()
            emitted = False
            try:
                completion_options = self._build_completion_options(
                    model=model,
                    prompt=prompt,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    stream=True,
                )
                response = await litellm.acompletion(
                    **completion_options,
                )
                async for chunk in response:
                    content = chunk.choices[0].delta.content
                    if content:
                        emitted = True
                        yield content
                latency = int((time.time() - start) * 1000)
                log.info("LLM stream complete", provider=provider, model=model, latency_ms=latency)
                return
            except Exception as exc:
                last_error = exc
                log.warning("LLM stream provider failed; trying fallback", provider=provider, error=str(exc))
                if emitted:
                    yield f"\n\n[{self._public_error_message(exc)}]"
                    return

        yield f"\n\n[{self._public_error_message(last_error or RuntimeError('no provider available'))}]"

    async def _complete(
        self,
        model: str,
        prompt: str,
        max_tokens: int,
        temperature: float,
        task: str = "main",
    ) -> str:
        candidates = self._expand_candidates(settings.llm_candidates(task), task=task)
        if not candidates:
            return self._llm_unavailable_message()

        import litellm

        self._set_litellm_keys()
        self._configure_langfuse(litellm)
        last_error: Optional[Exception] = None
        for provider, candidate_model in candidates:
            start = time.time()
            try:
                completion_options = self._build_completion_options(
                    model=candidate_model,
                    prompt=prompt,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    stream=False,
                )
                response = await litellm.acompletion(
                    **completion_options,
                )
                content = response.choices[0].message.content
                latency = int((time.time() - start) * 1000)
                log.info(
                    "LLM call complete",
                    provider=provider,
                    model=candidate_model,
                    task=task,
                    latency_ms=latency,
                    tokens=response.usage.total_tokens if response.usage else None,
                )
                return content
            except Exception as exc:
                last_error = exc
                log.warning(
                    "LLM provider failed; trying fallback",
                    provider=provider,
                    model=candidate_model,
                    task=task,
                    error=str(exc),
                )

        error = last_error or RuntimeError("No configured provider succeeded")
        log.error("All configured LLM providers failed", task=task, error=str(error))
        raise RuntimeError(self._public_error_message(error)) from error

    @staticmethod
    def _expand_candidates(
        candidates: list[tuple[str, str]],
        task: str = "main",
    ) -> list[tuple[str, str]]:
        """Append Gemini model fallbacks after primary provider candidates."""
        if not any(provider == "gemini" for provider, _ in candidates):
            return candidates

        fallback_pool = (
            [
                "gemini/gemini-3-flash-preview",
                "gemini/gemini-3.5-flash-lite",
                "gemini/gemini-3.1-flash-lite",
                "gemini/gemini-flash-lite-latest",
                "gemini/gemini-3.5-flash",
            ]
            if task == "main"
            else [
                "gemini/gemini-3.5-flash-lite",
                "gemini/gemini-3.1-flash-lite",
                "gemini/gemini-flash-lite-latest",
                "gemini/gemini-3-flash-preview",
            ]
        )
        seen = set(candidates)
        expanded = list(candidates)
        for model in fallback_pool:
            pair = ("gemini", model)
            if pair not in seen:
                expanded.append(pair)
                seen.add(pair)
        return expanded

    @classmethod
    def _build_completion_options(
        cls,
        model: str,
        prompt: str,
        max_tokens: int,
        temperature: float,
        stream: bool = False,
    ) -> dict:
        is_gemini_3 = model.startswith("gemini/gemini-3")
        # Gemini 3.x thinking models count reasoning tokens inside max_tokens.
        effective_max_tokens = max(max_tokens, 4096) if is_gemini_3 else max_tokens
        options = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": effective_max_tokens,
            "timeout": settings.llm_request_timeout_seconds,
            **cls._request_options(model),
        }
        if stream:
            options["stream"] = True
        if not is_gemini_3:
            options["temperature"] = temperature
        return options

    @staticmethod
    def _request_options(model: str) -> dict:
        if model.startswith("ollama/"):
            return {"api_base": settings.ollama_base_url}
        return {}

    @staticmethod
    def _public_error_message(exc: Exception) -> str:
        """Give learners an actionable message without leaking provider errors."""
        error = str(exc).lower()
        if "insufficient_quota" in error or "credit_balance_exhausted" in error:
            return (
                "Le quota API de ce fournisseur est épuisé. Vérifie sa limite gratuite, "
                "puis réessaie ou configure un autre fournisseur."
            )
        if "rate_limit" in error or "429" in error or "resource_exhausted" in error or "quota" in error:
            return "Le quota ou la limite de débit IA est atteint. Réessaie plus tard ou configure un autre fournisseur."
        return "Le service IA est temporairement indisponible. Réessaie plus tard."

    def _set_litellm_keys(self):
        """Configure les clés API pour LiteLLM."""
        import os

        if settings.anthropic_api_key:
            os.environ["ANTHROPIC_API_KEY"] = settings.anthropic_api_key
        if settings.openai_api_key:
            os.environ["OPENAI_API_KEY"] = settings.openai_api_key
        if settings.gemini_api_key:
            os.environ["GEMINI_API_KEY"] = settings.gemini_api_key
        if settings.openrouter_api_key:
            os.environ["OPENROUTER_API_KEY"] = settings.openrouter_api_key

        # Configuration Ollama pour le modèle local

    @staticmethod
    def _configure_langfuse(litellm_module) -> None:
        """Enable LiteLLM traces only when both Langfuse keys are configured."""
        public_key = settings.langfuse_public_key
        secret_key = settings.langfuse_secret_key
        if not public_key or not secret_key:
            return

        import os

        os.environ["LANGFUSE_PUBLIC_KEY"] = public_key
        os.environ["LANGFUSE_SECRET_KEY"] = secret_key
        os.environ["LANGFUSE_HOST"] = settings.langfuse_host.rstrip("/")

        callbacks = getattr(litellm_module, "success_callback", None)
        if callbacks is None:
            callbacks = []
        elif isinstance(callbacks, str):
            callbacks = [callbacks]
        else:
            callbacks = list(callbacks)
        if "langfuse" not in callbacks:
            callbacks.append("langfuse")
        litellm_module.success_callback = callbacks

    @staticmethod
    def _llm_unavailable_message() -> str:
        return (
            "Aucun modèle IA n'est configuré. Ajoute une clé fournisseur dans `.env` "
            "ou active un modèle Ollama local."
        )


# Instance globale
llm_gateway = LLMGateway()
