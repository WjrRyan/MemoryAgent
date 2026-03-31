"""LLM service for analysis workflow."""

import logging
from typing import Any, AsyncGenerator, Optional

from langchain_openai import ChatOpenAI
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.outputs import LLMResult

from memoryagent.config.settings import Settings, get_settings

logger = logging.getLogger(__name__)


class LLMService:
    """Service for LLM operations with model registry."""

    def __init__(self, settings: Optional[Settings] = None):
        """Initialize LLM service."""
        self.settings = settings or get_settings()
        self._models: dict[str, BaseChatModel] = {}
        self._current_model: Optional[str] = None
        self._initialize_default_model()

    def _initialize_default_model(self) -> None:
        """Initialize the default model."""
        model_name = self.settings.llm.default_model
        self._models[model_name] = self._create_model(model_name)
        self._current_model = model_name

    def _create_model(self, model_name: str) -> BaseChatModel:
        """Create a new ChatOpenAI instance."""
        return ChatOpenAI(
            model=model_name,
            temperature=self.settings.llm.temperature,
            max_tokens=self.settings.llm.max_tokens,
            api_key=self.settings.llm.openai_api_key,
            timeout=self.settings.llm.temperature,
        )

    def get_model(self, model_name: Optional[str] = None) -> BaseChatModel:
        """Get a model instance, creating if needed."""
        name = model_name or self._current_model or self.settings.llm.default_model

        if name not in self._models:
            self._models[name] = self._create_model(name)
            logger.info(f"Created new model instance: {name}")

        return self._models[name]

    async def ainvoke(
        self,
        messages: list[dict[str, str]],
        model_name: Optional[str] = None,
        **kwargs: Any,
    ) -> str:
        """Invoke LLM with messages and return response text."""
        model = self.get_model(model_name)

        # Convert messages to LangChain format
        lc_messages = []
        for msg in messages:
            if msg["role"] == "system":
                lc_messages.append(SystemMessage(content=msg["content"]))
            elif msg["role"] == "user":
                lc_messages.append(HumanMessage(content=msg["content"]))
            elif msg["role"] == "assistant":
                lc_messages.append(AIMessage(content=msg["content"]))

        response = await model.ainvoke(lc_messages, **kwargs)
        return response.content

    async def astream(
        self,
        messages: list[dict[str, str]],
        model_name: Optional[str] = None,
        **kwargs: Any,
    ) -> AsyncGenerator[str, None]:
        """Stream LLM responses."""
        model = self.get_model(model_name)

        lc_messages = []
        for msg in messages:
            if msg["role"] == "system":
                lc_messages.append(SystemMessage(content=msg["content"]))
            elif msg["role"] == "user":
                lc_messages.append(HumanMessage(content=msg["content"]))
            elif msg["role"] == "assistant":
                lc_messages.append(AIMessage(content=msg["content"]))

        async for chunk in model.astream(lc_messages, **kwargs):
            if hasattr(chunk, "content") and chunk.content:
                yield chunk.content

    async def ainvoke_json(
        self,
        messages: list[dict[str, str]],
        model_name: Optional[str] = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Invoke LLM and parse JSON response."""
        import json

        response = await self.ainvoke(messages, model_name, **kwargs)

        # Try to extract JSON from response
        try:
            # First try direct parse
            return json.loads(response)
        except json.JSONDecodeError:
            # Try to find JSON in markdown code blocks
            import re

            json_match = re.search(r"```json\s*(.*?)\s*```", response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group(1))

            # Try plain code block
            code_match = re.search(r"```\s*(.*?)\s*```", response, re.DOTALL)
            if code_match:
                try:
                    return json.loads(code_match.group(1))
                except json.JSONDecodeError:
                    pass

            # Try to find JSON-like object
            obj_match = re.search(r"\{.*\}", response, re.DOTALL)
            if obj_match:
                try:
                    return json.loads(obj_match.group(0))
                except json.JSONDecodeError:
                    pass

            raise ValueError(f"Could not parse JSON from response: {response}")

    def swap_model(self, model_name: str) -> None:
        """Hot-swap to a different model."""
        if model_name != self._current_model:
            self._current_model = model_name
            if model_name not in self._models:
                self._models[model_name] = self._create_model(model_name)
            logger.info(f"Swapped to model: {model_name}")

    def list_models(self) -> list[str]:
        """List available models."""
        return list(self._models.keys())

    def clear_cache(self) -> None:
        """Clear model cache."""
        self._models.clear()
        self._initialize_default_model()
        logger.info("Cleared model cache")


# Global LLM service instance
_llm_service: Optional[LLMService] = None


def get_llm_service(settings: Optional[Settings] = None) -> LLMService:
    """Get global LLM service instance."""
    global _llm_service
    if _llm_service is None:
        _llm_service = LLMService(settings)
    return _llm_service
