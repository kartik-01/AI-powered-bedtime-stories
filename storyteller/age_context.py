from __future__ import annotations
import re
from storyteller.schemas import AgeBand, StoryRequest
_AGE_HINT_PREFIX = '\n\n[Parent provided listener age hint:'
_DIGIT_AGE = re.compile('(?:^|\\b)(?:age|aged|turning|almost|about|around)\\s*[:\\s]*(\\d{1,2})\\b|\\b(\\d{1,2})\\s*(?:years?\\s*old|y\\.?o\\.?|yo\\b)|\\bfor\\s+(?:a|my|the)\\s+(\\d{1,2})\\s*(?:year|yr)s?\\s*old', re.IGNORECASE)

def augment_router_input(raw_request: str, age_hint: str | None) -> str:
    base = raw_request.strip()
    if not age_hint or not age_hint.strip():
        return base
    return f'{base}{_AGE_HINT_PREFIX} {age_hint.strip()}]'

def parse_listener_age_years(text: str) -> int | None:
    m = _DIGIT_AGE.search(text)
    if not m:
        return None
    for g in m.groups():
        if g:
            try:
                n = int(g)
            except ValueError:
                return None
            if 3 <= n <= 12:
                return n
            return None
    return None

def years_to_age_band(years: int) -> AgeBand:
    if years <= 7:
        return '5-7'
    return '8-10'

def maybe_retarget_request_for_age_feedback(request: StoryRequest, feedback: str) -> tuple[StoryRequest, bool]:
    years = parse_listener_age_years(feedback)
    if years is None:
        return (request, False)
    new_band = years_to_age_band(years)
    if new_band == request.age_band:
        return (request, False)
    elements = list(request.requested_elements)
    tag = f'listener is approximately {years} years old (use age band {new_band})'
    if tag not in elements:
        elements.append(tag)
    return (request.model_copy(update={'age_band': new_band, 'requested_elements': elements}), True)

def strip_router_age_hint_tag(text: str) -> str:
    idx = text.find(_AGE_HINT_PREFIX)
    if idx == -1:
        return text.strip()
    return text[:idx].strip()
