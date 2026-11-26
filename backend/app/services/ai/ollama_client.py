import asyncio
import json
import logging
import re
from typing import Any, AsyncGenerator, Dict, List, Optional, Tuple, Type, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import settings

logger = logging.getLogger("codesense.ollama")

T = TypeVar("T", bound=BaseModel)


class OllamaUnavailableError(Exception):
    """Raised when Ollama daemon is offline, unreachable, or missing the target model."""


class OllamaGenerationError(Exception):
    """Raised when Ollama returns malformed, empty, or timed-out output."""


def _strip_json_fences(raw: str) -> str:
    text = raw.strip()
    fence_match = re.match(r"^```(?:json)?\s*\n?(.*?)\n?```$", text, re.DOTALL | re.IGNORECASE)
    if fence_match:
        return fence_match.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        return text[start : end + 1]
    return text


def strip_python_fences(raw: str) -> str:
    text = raw.strip()
    fence_match = re.match(r"^```(?:python|py)?\s*\n(.*?)\n?```$", text, re.DOTALL | re.IGNORECASE)
    if fence_match:
        text = fence_match.group(1)
    lines = text.splitlines()
    non_empty = [ln for ln in lines if ln.strip()]
    if non_empty and all(re.match(r"^\d+:(?: |$)", ln) for ln in non_empty):
        text = "\n".join(re.sub(r"^\d+:(?: |$)", "", ln) for ln in lines)
    return text


class AsyncOllamaClient:
    """Reusable asynchronous HTTP client for local Ollama inference.
    Features connection pooling, bounded concurrency, timeouts, transient retry,
    Pydantic JSON repair retry, and cooperative SSE stream cancellation.
    """

    def __init__(
        self,
        base_url: Optional[str] = None,
        default_model: Optional[str] = None,
    ):
        self.base_url = (base_url or settings.OLLAMA_HOST).rstrip("/")
        self.default_model = default_model or settings.OLLAMA_MODEL
        self._semaphore = asyncio.Semaphore(settings.OLLAMA_MAX_CONCURRENCY)
        self._client: Optional[httpx.AsyncClient] = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=httpx.Timeout(
                    connect=settings.OLLAMA_CONNECT_TIMEOUT,
                    read=settings.OLLAMA_TIMEOUT_SECONDS,
                    write=10.0,
                    pool=5.0,
                ),
                limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
            )
        return self._client

    async def close(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    async def check_health(self, model_name: Optional[str] = None) -> Dict[str, Any]:
        target_model = model_name or self.default_model
        client = self._get_client()
        try:
            resp = await client.get("/api/tags", timeout=settings.OLLAMA_CONNECT_TIMEOUT)
            if resp.status_code != 200:
                return {
                    "available": False,
                    "status": "DEGRADED",
                    "configured_model": target_model,
                    "model_loaded": False,
                    "installed_models": [],
                    "detail": f"Ollama returned HTTP {resp.status_code}",
                }
            data = resp.json()
            models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
            model_found = any(
                m == target_model or (":" not in target_model and m.split(":")[0] == target_model)
                for m in models
            )
            return {
                "available": model_found,
                "status": "UP" if model_found else "MODEL_MISSING",
                "configured_model": target_model,
                "model_loaded": model_found,
                "installed_models": models,
                "detail": "Ready for local inference." if model_found else f"Model '{target_model}' not pulled in Ollama.",
            }
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.TimeoutException) as exc:
            return {
                "available": False,
                "status": "UNAVAILABLE",
                "configured_model": target_model,
                "model_loaded": False,
                "installed_models": [],
                "detail": f"Ollama service unreachable at {self.base_url}: {type(exc).__name__}",
            }
        except Exception as exc:
            return {
                "available": False,
                "status": "UNAVAILABLE",
                "configured_model": target_model,
                "model_loaded": False,
                "installed_models": [],
                "detail": f"Ollama health check error: {exc}",
            }

    async def generate_chat(
        self,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        json_mode: bool = False,
        model: Optional[str] = None,
    ) -> Dict[str, Any]:
        target_model = model or self.default_model
        payload: Dict[str, Any] = {
            "model": target_model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature if temperature is not None else settings.OLLAMA_DEFAULT_TEMPERATURE,
                "num_predict": max_tokens if max_tokens is not None else settings.OLLAMA_MAX_TOKENS,
            },
        }
        if json_mode:
            payload["format"] = "json"

        client = self._get_client()
        last_exc: Optional[Exception] = None

        async with self._semaphore:
            for attempt in range(2):
                try:
                    resp = await client.post("/api/chat", json=payload)
                    if resp.status_code == 404:
                        raise OllamaUnavailableError(
                            f"Model '{target_model}' not found in Ollama. Run `ollama pull {target_model}`."
                        )
                    if resp.status_code in (502, 503, 504) and attempt == 0:
                        await asyncio.sleep(1.0)
                        continue
                    if resp.status_code >= 400:
                        raise OllamaGenerationError(
                            f"Ollama API error HTTP {resp.status_code}: {resp.text[:300]}"
                        )

                    data = resp.json()
                    content = (data.get("message") or {}).get("content", "")
                    if not content or not content.strip():
                        raise OllamaGenerationError("Ollama returned an empty response.")

                    return {
                        "content": content,
                        "model": data.get("model", target_model),
                        "eval_count": int(data.get("eval_count") or 0),
                        "prompt_eval_count": int(data.get("prompt_eval_count") or 0),
                        "done_reason": data.get("done_reason", "stop"),
                    }
                except httpx.ConnectError as exc:
                    raise OllamaUnavailableError(
                        f"Local Ollama daemon unreachable at {self.base_url}."
                    ) from exc
                except (httpx.ConnectTimeout, httpx.ReadTimeout, httpx.RemoteProtocolError) as exc:
                    last_exc = exc
                    if attempt == 0:
                        logger.warning("Transient Ollama error (%s); retrying once after 1.0s.", type(exc).__name__)
                        await asyncio.sleep(1.0)
                        continue
                    raise OllamaGenerationError(f"Ollama inference timed out: {exc}") from exc

        raise OllamaGenerationError(f"Ollama request failed: {last_exc}")

    async def generate_structured_json(
        self,
        messages: List[Dict[str, str]],
        schema_cls: Type[T],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        model: Optional[str] = None,
    ) -> Tuple[T, Dict[str, Any]]:
        working_messages = list(messages)
        last_error: Optional[str] = None

        for attempt in range(2):
            meta = await self.generate_chat(
                messages=working_messages,
                temperature=temperature,
                max_tokens=max_tokens,
                json_mode=True,
                model=model,
            )
            raw_content = meta["content"]
            if meta.get("done_reason") == "length":
                last_error = "Model output was truncated due to token limit."
            else:
                try:
                    cleaned = _strip_json_fences(raw_content)
                    parsed = json.loads(cleaned)
                    validated = schema_cls.model_validate(parsed)
                    return validated, meta
                except (json.JSONDecodeError, ValidationError) as exc:
                    last_error = f"JSON/Schema validation error: {exc}"

            if attempt == 0:
                logger.warning("Structured JSON validation failed (%s); executing single repair retry.", last_error)
                working_messages.append({"role": "assistant", "content": raw_content})
                working_messages.append({
                    "role": "user",
                    "content": (
                        f"Your previous JSON output failed validation with error:\n{last_error}\n"
                        "Return ONLY valid, complete JSON matching every required schema field."
                    ),
                })

        raise OllamaGenerationError(f"Failed to obtain valid structured JSON after retry: {last_error}")

    async def stream_chat(
        self,
        messages: List[Dict[str, str]],
        cancel_event: Optional[asyncio.Event] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        model: Optional[str] = None,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        target_model = model or self.default_model
        payload: Dict[str, Any] = {
            "model": target_model,
            "messages": messages,
            "stream": True,
            "options": {
                "temperature": temperature if temperature is not None else settings.OLLAMA_DEFAULT_TEMPERATURE,
                "num_predict": max_tokens if max_tokens is not None else settings.OLLAMA_MAX_TOKENS,
            },
        }
        client = self._get_client()

        async with self._semaphore:
            try:
                async with client.stream(
                    "POST",
                    "/api/chat",
                    json=payload,
                    timeout=httpx.Timeout(
                        connect=settings.OLLAMA_CONNECT_TIMEOUT,
                        read=settings.OLLAMA_STREAM_INACTIVITY_TIMEOUT,
                        write=10.0,
                        pool=5.0,
                    ),
                ) as response:
                    if response.status_code == 404:
                        raise OllamaUnavailableError(
                            f"Model '{target_model}' not found in Ollama. Run `ollama pull {target_model}`."
                        )
                    if response.status_code >= 400:
                        body = await response.aread()
                        raise OllamaGenerationError(
                            f"Ollama stream error HTTP {response.status_code}: {body.decode('utf-8', 'replace')[:300]}"
                        )

                    async for line in response.aiter_lines():
                        if cancel_event is not None and cancel_event.is_set():
                            logger.info("SSE client disconnected; cancelling upstream Ollama stream.")
                            await response.aclose()
                            return
                        if not line or not line.strip():
                            continue
                        try:
                            chunk_obj = json.loads(line)
                        except json.JSONDecodeError:
                            continue

                        msg = chunk_obj.get("message") or {}
                        delta = msg.get("content", "")
                        done = bool(chunk_obj.get("done", False))

                        if delta:
                            yield {"chunk": delta, "done": False}
                        if done:
                            yield {
                                "chunk": "",
                                "done": True,
                                "model": chunk_obj.get("model", target_model),
                                "eval_count": int(chunk_obj.get("eval_count") or 0),
                                "prompt_eval_count": int(chunk_obj.get("prompt_eval_count") or 0),
                                "done_reason": chunk_obj.get("done_reason", "stop"),
                            }
                            return
            except httpx.ConnectError as exc:
                raise OllamaUnavailableError(
                    f"Local Ollama daemon unreachable at {self.base_url}."
                ) from exc
            except (httpx.ConnectTimeout, httpx.ReadTimeout) as exc:
                raise OllamaGenerationError(f"Ollama streaming timed out: {exc}") from exc


ollama_client = AsyncOllamaClient()
