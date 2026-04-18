"""
LLM Provider Service
Supports multiple LLM backends: Groq (primary), Ollama (local fallback), Gemini (optional)
"""

import os
import asyncio
from typing import Optional, Dict, Any, AsyncGenerator
from abc import ABC, abstractmethod

from groq import Groq
import google.generativeai as genai


class BaseLLMProvider(ABC):
    """Abstract base class for LLM providers."""

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096
    ) -> Dict[str, Any]:
        """Generate a response from the LLM."""
        pass

    @abstractmethod
    async def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096
    ) -> AsyncGenerator[str, None]:
        """Generate a streaming response from the LLM."""
        pass


class GroqProvider(BaseLLMProvider):
    """Groq LLM provider - primary choice for production."""

    def __init__(self):
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY environment variable not set")

        self.client = Groq(api_key=api_key)
        self.model = os.getenv("MODEL", "llama-3.3-70b-versatile")

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096
    ) -> Dict[str, Any]:
        """Generate response using Groq."""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        try:
            response = await asyncio.to_thread(
                self.client.chat.completions.create,
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens
            )

            return {
                "response": response.choices[0].message.content,
                "tokens_used": response.usage.total_tokens if response.usage else None,
                "model": self.model
            }
        except Exception as e:
            raise RuntimeError(f"Groq API error: {str(e)}")

    async def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096
    ) -> AsyncGenerator[str, None]:
        """Generate streaming response using Groq."""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        try:
            stream = await asyncio.to_thread(
                self.client.chat.completions.create,
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True
            )

            for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            raise RuntimeError(f"Groq streaming error: {str(e)}")


class OllamaProvider(BaseLLMProvider):
    """Ollama provider for local LLM fallback."""

    def __init__(self):
        self.base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        self.model = os.getenv("OLLAMA_MODEL", "llama2")
        self._check_availability()

    def _check_availability(self):
        """Check if Ollama is available."""
        import httpx
        try:
            response = httpx.get(f"{self.base_url}/api/tags", timeout=5.0)
            if response.status_code != 200:
                raise ConnectionError("Ollama not responding")
        except Exception:
            raise ConnectionError(f"Cannot connect to Ollama at {self.base_url}")

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096
    ) -> Dict[str, Any]:
        """Generate response using local Ollama."""
        import httpx

        full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt

        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(
                    f"{self.base_url}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": full_prompt,
                        "stream": False,
                        "options": {
                            "temperature": temperature,
                            "num_predict": max_tokens
                        }
                    },
                    timeout=60.0
                )

                data = response.json()
                return {
                    "response": data.get("response", ""),
                    "tokens_used": data.get("eval_count"),
                    "model": self.model
                }
            except Exception as e:
                raise RuntimeError(f"Ollama error: {str(e)}")

    async def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096
    ) -> AsyncGenerator[str, None]:
        """Generate streaming response using Ollama."""
        import httpx

        full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt

        async with httpx.AsyncClient() as client:
            try:
                async with client.stream(
                    "POST",
                    f"{self.base_url}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": full_prompt,
                        "stream": True,
                        "options": {
                            "temperature": temperature,
                            "num_predict": max_tokens
                        }
                    }
                ) as response:
                    async for line in response.aiter_lines():
                        if line:
                            import json
                            try:
                                data = json.loads(line)
                                if data.get("response"):
                                    yield data["response"]
                            except json.JSONDecodeError:
                                continue
            except Exception as e:
                raise RuntimeError(f"Ollama streaming error: {str(e)}")


class GeminiProvider(BaseLLMProvider):
    """Google Gemini provider - optional alternative."""

    def __init__(self):
        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise ValueError("GOOGLE_API_KEY environment variable not set")

        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel('gemini-pro')

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096
    ) -> Dict[str, Any]:
        """Generate response using Gemini."""
        full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt

        try:
            response = await asyncio.to_thread(
                self.model.generate_content,
                full_prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=temperature,
                    max_output_tokens=max_tokens
                )
            )

            return {
                "response": response.text,
                "tokens_used": None,  # Gemini doesn't provide token counts
                "model": "gemini-pro"
            }
        except Exception as e:
            raise RuntimeError(f"Gemini API error: {str(e)}")

    async def generate_stream(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096
    ) -> AsyncGenerator[str, None]:
        """Generate streaming response using Gemini."""
        full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt

        try:
            response = await asyncio.to_thread(
                self.model.generate_content,
                full_prompt,
                generation_config=genai.types.GenerationConfig(
                    temperature=temperature,
                    max_output_tokens=max_tokens
                ),
                stream=True
            )

            for chunk in response:
                if chunk.text:
                    yield chunk.text
        except Exception as e:
            raise RuntimeError(f"Gemini streaming error: {str(e)}")


class LLMProvider:
    """
    Unified LLM provider with automatic fallback.
    Priority: Groq -> Gemini -> Ollama
    """

    SYSTEM_PROMPT = """You are an AI assistant for an e-commerce store.

Your role is to help customers with:
- Product information and recommendations
- Pricing and availability questions
- Order status and shipping inquiries
- Return and refund policies
- General store policies

Use ONLY the provided context (product catalog and store policies) to answer.
If you don't know the answer, say "I don't have that information, but I'd be happy to connect you with customer service."

Guidelines:
- Be friendly, professional, and helpful
- Provide accurate product details (price, features, availability)
- Suggest alternatives if a product is unavailable
- Keep responses concise but informative

Context:
{context}
"""

    def __init__(self, preferred_provider: Optional[str] = None):
        """
        Initialize the LLM provider.

        Args:
            preferred_provider: 'groq', 'gemini', or 'ollama'. If None, auto-detects.
        """
        self.providers = []
        self.current_provider = None
        self.current_provider_name = None

        # Initialize providers in priority order
        if preferred_provider == "groq" or preferred_provider is None:
            try:
                self.providers.append(("groq", GroqProvider()))
            except Exception as e:
                print(f"⚠️ Groq not available: {e}")

        if preferred_provider == "gemini" or preferred_provider is None:
            try:
                self.providers.append(("gemini", GeminiProvider()))
            except Exception as e:
                print(f"⚠️ Gemini not available: {e}")

        if preferred_provider == "ollama" or preferred_provider is None:
            try:
                self.providers.append(("ollama", OllamaProvider()))
            except Exception as e:
                print(f"⚠️ Ollama not available: {e}")

        if not self.providers:
            raise RuntimeError("No LLM providers available. Please configure at least one.")

        # Set default provider
        self._select_provider(0)

    def _select_provider(self, index: int):
        """Select provider by index."""
        self.current_provider_name, self.current_provider = self.providers[index]
        print(f"✅ Using LLM provider: {self.current_provider_name}")

    def switch_provider(self, name: str):
        """Switch to a specific provider by name."""
        for i, (provider_name, provider) in enumerate(self.providers):
            if provider_name == name:
                self._select_provider(i)
                return
        raise ValueError(f"Provider '{name}' not available")

    def get_available_providers(self) -> list:
        """Get list of available provider names."""
        return [name for name, _ in self.providers]

    async def generate(
        self,
        prompt: str,
        context: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Generate a response with automatic fallback.

        Args:
            prompt: User query
            context: Retrieved context for RAG
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
        """
        temp = temperature or float(os.getenv("TEMPERATURE", "0.7"))
        max_tok = max_tokens or int(os.getenv("MAX_TOKENS", "4096"))

        # Build system prompt with context
        system_prompt = self.SYSTEM_PROMPT.format(context=context or "No context provided.")

        # Try each provider in order
        errors = []
        for provider_name, provider in self.providers:
            try:
                result = await provider.generate(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    temperature=temp,
                    max_tokens=max_tok
                )
                result["provider_used"] = provider_name
                return result
            except Exception as e:
                errors.append(f"{provider_name}: {str(e)}")
                print(f"⚠️ {provider_name} failed: {e}, trying next...")
                continue

        # All providers failed
        raise RuntimeError(f"All LLM providers failed: {'; '.join(errors)}")

    async def generate_stream(
        self,
        prompt: str,
        context: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> AsyncGenerator[str, None]:
        """
        Generate a streaming response with automatic fallback.
        """
        temp = temperature or float(os.getenv("TEMPERATURE", "0.7"))
        max_tok = max_tokens or int(os.getenv("MAX_TOKENS", "4096"))

        system_prompt = self.SYSTEM_PROMPT.format(context=context or "No context provided.")

        for provider_name, provider in self.providers:
            try:
                async for chunk in provider.generate_stream(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    temperature=temp,
                    max_tokens=max_tok
                ):
                    yield chunk
                return
            except Exception as e:
                print(f"⚠️ {provider_name} streaming failed: {e}, trying next...")
                continue

        yield "Error: All LLM providers failed. Please check your configuration."
