from __future__ import annotations
from storyteller.agents.router import route

def test_route_parses_full_request(fake_llm) -> None:
    fake_llm.defaults['router'] = {'category': 'friendship', 'themes': ['friendship', 'everyday adventures'], 'main_characters': ['Alice', 'Bob the cat'], 'age_band': '5-10', 'requested_elements': ['Alice and Bob are best friends', 'Bob is a cat'], 'tone_hint': 'warm and gentle'}
    raw = 'A story about Alice and her cat Bob.'
    request, usage = route(fake_llm, raw)
    assert request.raw_request == raw
    assert request.category == 'friendship'
    assert request.main_characters == ['Alice', 'Bob the cat']
    assert request.age_band == '5-10'
    assert 'Bob is a cat' in request.requested_elements
    assert usage.agent == 'router'

def test_route_applies_defaults_when_optional_fields_missing(fake_llm) -> None:
    fake_llm.defaults['router'] = {'category': 'calming'}
    request, _ = route(fake_llm, 'something sleepy')
    assert request.category == 'calming'
    assert request.themes == []
    assert request.main_characters == []
    assert request.age_band == '5-10'
