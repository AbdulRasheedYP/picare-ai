"""intelligence.gemini_client: Google Gemini multimodal & embedding client adapter."""

import asyncio
from collections.abc import Callable
from typing import Protocol, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

from app.modules.intelligence.prompts import (
    EXTRACTION_SYSTEM_PROMPT,
    INVESTIGATION_SYSTEM_PROMPT,
)
from app.modules.intelligence.schemas import ExtractionResult, InvestigationPlan
from app.shared.config import Settings

TModel = TypeVar("TModel", bound=BaseModel)


class GeminiPipelineError(Exception):
    """Raised when Gemini API execution or structured validation fails."""


class GeminiAnalyzer(Protocol):
    """Protocol abstracting Gemini calls for testability and clean boundaries."""

    async def extract_report_facts(
        self,
        prompt: str,
        images: list[tuple[bytes, str]],
    ) -> ExtractionResult:
        """Analyze redacted report text and screenshots into ExtractionResult."""
        ...

    async def synthesize_investigation(self, prompt: str) -> InvestigationPlan:
        """Generate debugging hypotheses, steps, and verification checklist."""
        ...

    async def generate_embedding(self, text: str, dims: int) -> list[float]:
        """Generate a semantic embedding vector of dimension `dims`."""
        ...


class GoogleGeminiAnalyzer:
    """Production Gemini client using the official google-genai SDK with bounded retries."""

    def __init__(
        self,
        settings: Settings,
        max_retries: int = 2,
        retry_base_delay: float = 0.5,
    ) -> None:
        self._api_key = settings.gemini_api_key
        self._analysis_model = settings.gemini_analysis_model
        self._embedding_model = settings.gemini_embedding_model
        self._max_retries = max_retries
        self._retry_base_delay = retry_base_delay
        self._client: genai.Client | None = None

    def _get_client(self) -> genai.Client:
        if not self._api_key:
            raise GeminiPipelineError("GEMINI_API_KEY is not configured.")
        if self._client is None:
            self._client = genai.Client(api_key=self._api_key)
        return self._client

    async def _run_with_retries(self, fn: Callable[[], TModel]) -> TModel:
        last_exc: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                return await asyncio.to_thread(fn)
            except GeminiPipelineError:
                raise
            except Exception as exc:
                last_exc = exc
                if attempt < self._max_retries:
                    await asyncio.sleep(self._retry_base_delay * (2**attempt))
        raise GeminiPipelineError(f"Gemini request failed after retries: {last_exc}") from last_exc

    async def extract_report_facts(
        self,
        prompt: str,
        images: list[tuple[bytes, str]],
    ) -> ExtractionResult:
        """Run multimodal extraction (text + screenshots) with structured JSON schema."""
        client = self._get_client()
        parts: list[types.Part] = [types.Part.from_text(text=prompt)]
        for img_bytes, mime_type in images:
            parts.append(types.Part.from_bytes(data=img_bytes, mime_type=mime_type))
        content = types.Content(role="user", parts=parts)

        def _call() -> ExtractionResult:
            response = client.models.generate_content(
                model=self._analysis_model,
                contents=content,
                config=types.GenerateContentConfig(
                    system_instruction=EXTRACTION_SYSTEM_PROMPT,
                    temperature=0.1,
                    response_mime_type="application/json",
                    response_schema=ExtractionResult,
                ),
            )
            if not response.text:
                raise GeminiPipelineError("Gemini returned empty extraction payload.")
            return ExtractionResult.model_validate_json(response.text)

        return await self._run_with_retries(_call)

    async def synthesize_investigation(self, prompt: str) -> InvestigationPlan:
        """Synthesize hypotheses, debugging steps, solutions, and verification checklist."""
        client = self._get_client()

        def _call() -> InvestigationPlan:
            response = client.models.generate_content(
                model=self._analysis_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=INVESTIGATION_SYSTEM_PROMPT,
                    temperature=0.2,
                    response_mime_type="application/json",
                    response_schema=InvestigationPlan,
                ),
            )
            if not response.text:
                raise GeminiPipelineError("Gemini returned empty investigation payload.")
            return InvestigationPlan.model_validate_json(response.text)

        return await self._run_with_retries(_call)

    async def generate_embedding(self, text: str, dims: int) -> list[float]:
        """Generate a normalized semantic vector embedding for pgvector search."""
        client = self._get_client()
        last_exc: Exception | None = None

        def _call() -> list[float]:
            response = client.models.embed_content(
                model=self._embedding_model,
                contents=text,
                config=types.EmbedContentConfig(
                    task_type="SEMANTIC_SIMILARITY",
                    output_dimensionality=dims,
                ),
            )
            embeddings = response.embeddings or []
            if not embeddings or not embeddings[0].values:
                raise GeminiPipelineError("Gemini returned empty embedding vector.")
            return [float(v) for v in embeddings[0].values]

        for attempt in range(self._max_retries + 1):
            try:
                return await asyncio.to_thread(_call)
            except GeminiPipelineError:
                raise
            except Exception as exc:
                last_exc = exc
                if attempt < self._max_retries:
                    await asyncio.sleep(self._retry_base_delay * (2**attempt))

        raise GeminiPipelineError(
            f"Gemini embedding failed after retries: {last_exc}"
        ) from last_exc
