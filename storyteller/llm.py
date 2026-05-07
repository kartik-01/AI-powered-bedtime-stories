from __future__ import annotations
import json
import logging
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, TypeVar
from pydantic import BaseModel, ValidationError
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential
from storyteller.config import MODEL
from storyteller.schemas import UsageRecord
logger = logging.getLogger('storyteller.llm')

class LLMError(RuntimeError):
    pass

@dataclass
class CompletionResult:
    content: str
    usage: UsageRecord

class LLMClient(Protocol):

    def complete(self, *, agent: str, system: str, user: str, temperature: float, max_tokens: int, json_mode: bool) -> CompletionResult:
        ...

class OpenAIClient:

    def __init__(self, *, api_key: str | None=None, model: str=MODEL) -> None:
        from openai import OpenAI
        key = api_key or os.getenv('OPENAI_API_KEY')
        if not key:
            raise LLMError('OPENAI_API_KEY is not set. Copy .env.example to .env and add your key.')
        self._client = OpenAI(api_key=key)
        self._model = model

    @retry(reraise=True, stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8), retry=retry_if_exception_type(Exception))
    def _raw_call(self, *, system: str, user: str, temperature: float, max_tokens: int, json_mode: bool) -> tuple[str, int, int]:
        kwargs: dict[str, Any] = {'model': self._model, 'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}], 'temperature': temperature, 'max_tokens': max_tokens}
        if json_mode:
            kwargs['response_format'] = {'type': 'json_object'}
        resp = self._client.chat.completions.create(**kwargs)
        content = resp.choices[0].message.content or ''
        usage = resp.usage
        return (content, usage.prompt_tokens if usage else 0, usage.completion_tokens if usage else 0)

    def complete(self, *, agent: str, system: str, user: str, temperature: float, max_tokens: int, json_mode: bool) -> CompletionResult:
        start = time.perf_counter()
        try:
            content, p_tok, c_tok = self._raw_call(system=system, user=user, temperature=temperature, max_tokens=max_tokens, json_mode=json_mode)
        except Exception as exc:
            raise LLMError(f'OpenAI call failed for agent={agent}: {exc}') from exc
        latency_ms = int((time.perf_counter() - start) * 1000)
        record = UsageRecord(agent=agent, prompt_tokens=p_tok, completion_tokens=c_tok, latency_ms=latency_ms)
        logger.debug('llm.complete agent=%s tokens=%d/%d latency_ms=%d', agent, p_tok, c_tok, latency_ms)
        return CompletionResult(content=content, usage=record)
_PROMPT_DIR = Path(__file__).parent / 'prompts'
ModelT = TypeVar('ModelT', bound=BaseModel)

def load_prompt(name: str) -> str:
    path = _PROMPT_DIR / f'{name}.md'
    if not path.exists():
        raise FileNotFoundError(f'prompt not found: {path}')
    return path.read_text(encoding='utf-8')

def parse_json_response(content: str, model_cls: type[ModelT], *, agent: str) -> ModelT:
    raw = content.strip()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        cleaned = _strip_code_fence(raw)
        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise LLMError(f'agent={agent} returned invalid JSON: {exc}\n---\n{raw[:500]}') from exc
    try:
        return model_cls.model_validate(data)
    except ValidationError as exc:
        raise LLMError(f'agent={agent} JSON failed schema {model_cls.__name__}: {exc}\n---\n{raw[:500]}') from exc

def _strip_code_fence(text: str) -> str:
    if text.startswith('```'):
        lines = text.splitlines()
        if lines and lines[0].startswith('```'):
            lines = lines[1:]
        if lines and lines[-1].strip() == '```':
            lines = lines[:-1]
        return '\n'.join(lines)
    return text
