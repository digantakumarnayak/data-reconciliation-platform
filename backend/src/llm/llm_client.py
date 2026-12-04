"""
Provider-agnostic LLM client.

Supported providers (set via LLM_PROVIDER env var):
  ollama   — local Ollama server at http://127.0.0.1:11434  (default)
  watsonx  — IBM watsonx.ai (requires WATSONX_API_KEY, WATSONX_PROJECT_ID)
  openai   — OpenAI or Azure OpenAI (requires OPENAI_API_KEY)
  groq     — Groq cloud (requires GROQ_API_KEY, free tier available)

Usage:
    client = LLMClient.from_env()          # reads LLM_PROVIDER from env
    client = LLMClient(provider="groq")    # explicit
    response = await client.complete(system="...", user="...")
"""
import os
import logging
from typing import Optional

logger = logging.getLogger(__name__)

# Default model names per provider — override with env vars if needed
_DEFAULT_MODELS = {
    "ollama":  os.environ.get("OLLAMA_MODEL",   "llama3.2"),
    "watsonx": os.environ.get("WATSONX_MODEL",  "ibm/granite-3-3-8b-instruct"),
    "openai":  os.environ.get("OPENAI_MODEL",   "gpt-4o-mini"),
    "groq":    os.environ.get("GROQ_MODEL",     "llama-3.3-70b-versatile"),
}

_OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434")

_VALID_PROVIDERS = ("ollama", "watsonx", "openai", "groq")


class LLMClient:
    """
    Thin async wrapper around LLM providers.
    All agents receive this object and call only `complete()`.
    """

    def __init__(self, provider: str = "ollama", model: Optional[str] = None):
        self.provider = provider.lower()
        self.model = model or _DEFAULT_MODELS.get(self.provider, "llama3.2")

        if self.provider not in _VALID_PROVIDERS:
            raise ValueError(
                f"Unknown provider '{provider}'. Choose: {', '.join(_VALID_PROVIDERS)}"
            )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def complete(self, system: str, user: str) -> str:
        """
        Send a system + user prompt and return the assistant text.

        Args:
            system: System/role instruction for the model.
            user:   The user message / task description.

        Returns:
            The model's reply as a plain string.
        """
        logger.debug("LLMClient.complete [provider=%s model=%s]", self.provider, self.model)

        if self.provider == "ollama":
            return await self._complete_ollama(system, user)
        if self.provider == "watsonx":
            return await self._complete_watsonx(system, user)
        if self.provider == "openai":
            return await self._complete_openai(system, user)
        if self.provider == "groq":
            return await self._complete_groq(system, user)

        raise RuntimeError(f"Unhandled provider: {self.provider}")  # pragma: no cover

    # ------------------------------------------------------------------
    # Ollama backend
    # ------------------------------------------------------------------

    async def _complete_ollama(self, system: str, user: str) -> str:
        try:
            import ollama as _ollama
        except ImportError as exc:
            raise ImportError(
                "ollama package not installed. Run: pip install ollama==0.4.8"
            ) from exc

        messages = [
            {"role": "system",    "content": system},
            {"role": "user",      "content": user},
        ]

        # ollama.chat is synchronous; wrap in asyncio executor to avoid
        # blocking the event loop
        import asyncio
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            lambda: _ollama.chat(
                model=self.model,
                messages=messages,
                options={"temperature": 0.2},   # low temperature for factual tasks
            ),
        )
        return response["message"]["content"].strip()

    # ------------------------------------------------------------------
    # watsonx backend (IBM)
    # ------------------------------------------------------------------

    async def _complete_watsonx(self, system: str, user: str) -> str:
        try:
            from ibm_watsonx_ai import Credentials
            from ibm_watsonx_ai.foundation_models import ModelInference
        except ImportError as exc:
            raise ImportError(
                "ibm-watsonx-ai package not installed. "
                "Run: pip install ibm-watsonx-ai"
            ) from exc

        api_key    = os.environ.get("WATSONX_API_KEY")
        project_id = os.environ.get("WATSONX_PROJECT_ID")
        url        = os.environ.get("WATSONX_URL", "https://us-south.ml.cloud.ibm.com")

        if not api_key:
            raise EnvironmentError("WATSONX_API_KEY environment variable is not set.")
        if not project_id:
            raise EnvironmentError("WATSONX_PROJECT_ID environment variable is not set.")

        credentials = Credentials(api_key=api_key, url=url)
        model = ModelInference(
            model_id=self.model,
            credentials=credentials,
            project_id=project_id,
        )

        prompt = f"[SYSTEM]\n{system}\n\n[USER]\n{user}\n\n[ASSISTANT]"
        import asyncio
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            lambda: model.generate_text(prompt=prompt),
        )
        return result.strip()

    # ------------------------------------------------------------------
    # OpenAI backend
    # ------------------------------------------------------------------

    async def _complete_openai(self, system: str, user: str) -> str:
        try:
            from openai import AsyncOpenAI
        except ImportError as exc:
            raise ImportError(
                "openai package not installed. Run: pip install openai"
            ) from exc

        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            raise EnvironmentError("OPENAI_API_KEY environment variable is not set.")

        client = AsyncOpenAI(api_key=api_key)
        response = await client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user",   "content": user},
            ],
            temperature=0.2,
        )
        return response.choices[0].message.content.strip()

    # ------------------------------------------------------------------
    # Groq backend
    # ------------------------------------------------------------------

    async def _complete_groq(self, system: str, user: str) -> str:
        try:
            from groq import AsyncGroq
        except ImportError as exc:
            raise ImportError(
                "groq package not installed. Run: pip install groq"
            ) from exc

        api_key = os.environ.get("GROQ_API_KEY")
        if not api_key:
            raise EnvironmentError(
                "GROQ_API_KEY environment variable is not set. "
                "Get a free key at https://console.groq.com/keys"
            )

        client = AsyncGroq(api_key=api_key)
        response = await client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user",   "content": user},
            ],
            temperature=0.2,
        )
        return response.choices[0].message.content.strip()

    # ------------------------------------------------------------------
    # Factory helpers
    # ------------------------------------------------------------------

    @classmethod
    def from_env(cls) -> "LLMClient":
        """
        Create an LLMClient using the LLM_PROVIDER environment variable.
        Falls back to 'ollama' if the variable is not set.

        Example .env:
            LLM_PROVIDER=groq
            GROQ_API_KEY=gsk_...
            GROQ_MODEL=llama-3.3-70b-versatile   # optional, this is the default
        """
        provider = os.environ.get("LLM_PROVIDER", "ollama")
        return cls(provider=provider)

    def __repr__(self) -> str:
        return f"LLMClient(provider={self.provider!r}, model={self.model!r})"
