from __future__ import annotations
import json
from storyteller.length_contract import length_audit_payload
from storyteller.llm import LLMClient, load_prompt, parse_json_response
from storyteller.readability_contract import readability_audit_payload
from storyteller.schemas import Story, StoryOutline, StoryRequest, UsageRecord
from storyteller.tools import readability
_AGENT = 'reviser'
_SYSTEM = load_prompt('reviser')

def revise(client: LLMClient, request: StoryRequest, outline: StoryOutline, current: Story, critiques: list[str]) -> tuple[Story, UsageRecord]:
    mc = 4096 if any(('LENGTH (required)' in c or 'SIMPLIFY (required)' in c for c in critiques)) else 2400
    rep = readability.analyze(current, request.age_band)
    user_payload = {'request': request.model_dump(), 'outline': outline.model_dump(), 'current_draft': current.model_dump(), 'length_contract': length_audit_payload(current, outline), 'readability_contract': readability_audit_payload(current, rep, outline, request), 'critiques': critiques}
    result = client.complete(agent=_AGENT, system=_SYSTEM, user=json.dumps(user_payload, indent=2), temperature=0.6, max_tokens=mc, json_mode=True)
    parsed = parse_json_response(result.content, Story, agent=_AGENT)
    return (parsed, result.usage)
