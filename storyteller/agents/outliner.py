from __future__ import annotations
import json
from storyteller.config import STORY_DEFAULTS
from storyteller.length_contract import resolve_outline_word_range
from storyteller.llm import LLMClient, load_prompt, parse_json_response
from storyteller.schemas import StoryOutline, StoryRequest, UsageRecord
_AGENT = 'outliner'
_SYSTEM = load_prompt('outliner')

def clamp_outline_target_word_count(outline: StoryOutline, word_min: int, word_max: int) -> StoryOutline:
    twc = outline.target_word_count
    if word_min <= twc <= word_max:
        return outline
    fixed = max(word_min, min(word_max, twc))
    return outline.model_copy(update={'target_word_count': fixed})

def outline(client: LLMClient, request: StoryRequest) -> tuple[StoryOutline, UsageRecord]:
    word_min, word_max = resolve_outline_word_range(request.age_band, request.length_hint, defaults=STORY_DEFAULTS)
    user_payload = {'request': request.model_dump(), 'target_word_count_range': [word_min, word_max]}
    result = client.complete(agent=_AGENT, system=_SYSTEM, user=json.dumps(user_payload, indent=2), temperature=0.5, max_tokens=900, json_mode=True)
    parsed = parse_json_response(result.content, StoryOutline, agent=_AGENT)
    parsed = clamp_outline_target_word_count(parsed, word_min, word_max)
    midpoint = (word_min + word_max) // 2
    if parsed.target_word_count != midpoint:
        parsed = parsed.model_copy(update={'target_word_count': midpoint})
    return (parsed, result.usage)
