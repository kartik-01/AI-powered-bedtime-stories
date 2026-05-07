from __future__ import annotations
from pydantic import BaseModel
from storyteller.age_context import strip_router_age_hint_tag
from storyteller.llm import LLMClient, load_prompt, parse_json_response
from storyteller.schemas import AgeBand, Category, StoryRequest, UsageRecord
_AGENT = 'router'
_SYSTEM = load_prompt('router')

class _RouterOutput(BaseModel):
    category: Category
    themes: list[str] = []
    main_characters: list[str] = []
    age_band: AgeBand = '5-10'
    requested_elements: list[str] = []
    tone_hint: str = 'warm, gentle, bedtime-appropriate'

def route(client: LLMClient, raw_request: str) -> tuple[StoryRequest, UsageRecord]:
    result = client.complete(agent=_AGENT, system=_SYSTEM, user=raw_request, temperature=0.2, max_tokens=400, json_mode=True)
    parsed = parse_json_response(result.content, _RouterOutput, agent=_AGENT)
    stored_raw = strip_router_age_hint_tag(raw_request)
    request = StoryRequest(raw_request=stored_raw, **parsed.model_dump())
    return (request, result.usage)
