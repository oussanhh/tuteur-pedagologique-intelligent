import asyncio
import sys
from types import SimpleNamespace


def test_free_provider_is_first_when_configured(monkeypatch):
    from app.core.config import Settings

    monkeypatch.delenv("GEMINI_MAIN_MODEL", raising=False)
    configured = Settings(
        gemini_api_key="dummy-gemini",
        openai_api_key="dummy-openai",
        llm_provider_order="gemini,openai",
        _env_file=None,
    )
    assert configured.llm_candidates("main") == [
        ("gemini", "gemini/gemini-3.5-flash"),
        ("openai", "gpt-4o"),
    ]


def test_release_debug_environment_value_is_treated_as_disabled():
    from app.core.config import Settings

    assert Settings(debug="release", _env_file=None).debug is False


def test_paid_provider_is_not_used_by_free_default_order(monkeypatch):
    from app.core.config import Settings

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    configured = Settings(
        openai_api_key="dummy-paid-key",
        llm_provider_order="gemini,openrouter,ollama",
        _env_file=None,
    )
    assert configured.llm_candidates("main") == []


def test_openrouter_free_candidate_is_available_without_paid_keys():
    from app.core.config import Settings

    configured = Settings(
        gemini_api_key="",
        openrouter_api_key="dummy-free-key",
        openai_api_key="dummy-paid-key",
        llm_provider_order="gemini,openrouter,ollama",
        _env_file=None,
    )
    assert configured.llm_candidates("main") == [
        ("openrouter", "openrouter/openrouter/free"),
    ]


def test_langfuse_tracing_is_enabled_only_with_both_keys(monkeypatch):
    from app.core.config import settings
    from app.services.llm_gateway import LLMGateway

    fake_litellm = SimpleNamespace(success_callback=[])
    monkeypatch.setattr(settings, "langfuse_public_key", "test-public")
    monkeypatch.setattr(settings, "langfuse_secret_key", "test-secret")
    monkeypatch.setattr(settings, "langfuse_host", "https://langfuse.example/")
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_SECRET_KEY", raising=False)
    monkeypatch.delenv("LANGFUSE_HOST", raising=False)

    LLMGateway._configure_langfuse(fake_litellm)

    assert fake_litellm.success_callback == ["langfuse"]
    assert __import__("os").environ["LANGFUSE_HOST"] == "https://langfuse.example"


def test_langfuse_tracing_stays_off_without_keys(monkeypatch):
    from app.core.config import settings
    from app.services.llm_gateway import LLMGateway

    fake_litellm = SimpleNamespace(success_callback=[])
    monkeypatch.setattr(settings, "langfuse_public_key", None)
    monkeypatch.setattr(settings, "langfuse_secret_key", None)

    LLMGateway._configure_langfuse(fake_litellm)

    assert fake_litellm.success_callback == []


def test_completion_fails_over_to_second_provider(monkeypatch):
    from app.core.config import settings
    from app.services.llm_gateway import LLMGateway

    calls = []
    timeouts = []

    async def fake_acompletion(**kwargs):
        calls.append(kwargs["model"])
        timeouts.append(kwargs["timeout"])
        if len(calls) == 1:
            raise RuntimeError("provider quota exhausted")
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="réponse de secours"))],
            usage=None,
        )

    fake_litellm = SimpleNamespace(acompletion=fake_acompletion)
    monkeypatch.setitem(sys.modules, "litellm", fake_litellm)
    monkeypatch.setattr(LLMGateway, "_set_litellm_keys", lambda self: None)
    monkeypatch.setattr(
        type(settings),
        "llm_candidates",
        lambda self, task: [
            ("gemini", "gemini/gemini-3.8-flash"),
            ("openrouter", "openrouter/openrouter/free"),
        ],
    )

    result = asyncio.run(
        LLMGateway()._complete(
            model="gemini/gemini-3.8-flash",
            prompt="test",
            max_tokens=10,
            temperature=0,
            task="main",
        )
    )
    assert result == "réponse de secours"
    assert calls == [
        "gemini/gemini-3.8-flash",
        "openrouter/openrouter/free",
    ]
    assert timeouts == [30, 30]


def test_gemini_expands_fallback_models_when_primary_fails(monkeypatch):
    from app.core.config import settings
    from app.services.llm_gateway import LLMGateway

    calls = []

    async def fake_acompletion(**kwargs):
        calls.append(kwargs["model"])
        if len(calls) == 1:
            raise RuntimeError("429 quota exceeded")
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content="ok fallback"))],
            usage=None,
        )

    fake_litellm = SimpleNamespace(acompletion=fake_acompletion)
    monkeypatch.setitem(sys.modules, "litellm", fake_litellm)
    monkeypatch.setattr(LLMGateway, "_set_litellm_keys", lambda self: None)
    monkeypatch.setattr(
        type(settings),
        "llm_candidates",
        lambda self, task: [("gemini", "gemini/gemini-3.5-flash")],
    )

    result = asyncio.run(
        LLMGateway()._complete(
            model="gemini/gemini-3.5-flash",
            prompt="test",
            max_tokens=10,
            temperature=0,
            task="main",
        )
    )
    assert result == "ok fallback"
    assert calls == [
        "gemini/gemini-3.5-flash",
        "gemini/gemini-3-flash-preview",
    ]
