from __future__ import annotations
import json
from storyteller.llm import LLMClient, load_prompt, parse_json_response
from storyteller.schemas import Story, StoryOutline, StoryRequest, UsageRecord
_AGENT = 'writer'
_SYSTEM = load_prompt('writer')

def write(client: LLMClient, request: StoryRequest, outline: StoryOutline) -> tuple[Story, UsageRecord]:
    user_payload = {'request': request.model_dump(), 'outline': outline.model_dump()}
    result = client.complete(agent=_AGENT, system=_SYSTEM, user=json.dumps(user_payload, indent=2), temperature=0.8, max_tokens=2400, json_mode=True)
    parsed = parse_json_response(result.content, Story, agent=_AGENT)
    return (parsed, result.usage)
