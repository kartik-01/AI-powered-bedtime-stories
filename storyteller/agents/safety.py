from __future__ import annotations
import re
from storyteller.llm import LLMClient, load_prompt, parse_json_response
from storyteller.schemas import SafetyVerdict, UsageRecord
_AGENT = 'safety'
_SYSTEM = load_prompt('safety')
_HARD_BLOCK_PATTERNS = ['\\bgore\\b', '\\bbloody\\b', '\\bblood\\b', '\\bsex(ual)?\\b', '\\bporn\\b', '\\bdrug(s|gy|gie)?\\b', '\\bcocaine\\b', '\\bheroin\\b', '\\bsuicid', '\\bkill (the |him|her|them)', '\\btorture']

def precheck(raw_request: str) -> SafetyVerdict | None:
    text = raw_request.lower()
    for pattern in _HARD_BLOCK_PATTERNS:
        if re.search(pattern, text):
            return SafetyVerdict(allowed=False, reason='The request contains content not appropriate for a bedtime story.', suggested_substitution='Try a gentler version of your idea — for example, a brave character who solves a problem with kindness or cleverness.')
    return None

def review(client: LLMClient, raw_request: str) -> tuple[SafetyVerdict, UsageRecord | None]:
    fast = precheck(raw_request)
    if fast is not None:
        return (fast, None)
    result = client.complete(agent=_AGENT, system=_SYSTEM, user=raw_request, temperature=0.0, max_tokens=250, json_mode=True)
    verdict = parse_json_response(result.content, SafetyVerdict, agent=_AGENT)
    return (verdict, result.usage)
