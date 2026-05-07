from __future__ import annotations
import json
from collections import defaultdict, deque
from typing import Any
import pytest
from storyteller.llm import CompletionResult
from storyteller.schemas import UsageRecord

class FakeLLM:

    def __init__(self) -> None:
        self.defaults: dict[str, Any] = {}
        self._queues: dict[str, deque] = defaultdict(deque)
        self.calls: list[dict[str, Any]] = []

    def queue(self, agent: str, response: Any) -> None:
        self._queues[agent].append(response)

    def complete(self, *, agent: str, system: str, user: str, temperature: float, max_tokens: int, json_mode: bool) -> CompletionResult:
        self.calls.append({'agent': agent, 'user': user, 'temperature': temperature, 'json_mode': json_mode})
        if self._queues[agent]:
            payload = self._queues[agent].popleft()
        elif agent in self.defaults:
            payload = self.defaults[agent]
        else:
            raise AssertionError(f'FakeLLM has no scripted response for agent={agent}')
        content = payload if isinstance(payload, str) else json.dumps(payload)
        return CompletionResult(content=content, usage=UsageRecord(agent=agent, prompt_tokens=10, completion_tokens=20, latency_ms=1))

    def call_count(self, agent: str) -> int:
        return sum((1 for c in self.calls if c['agent'] == agent))

@pytest.fixture
def fake_llm() -> FakeLLM:
    return FakeLLM()
