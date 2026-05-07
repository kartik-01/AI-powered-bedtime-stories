import pytest
from storyteller.age_context import augment_router_input, maybe_retarget_request_for_age_feedback, parse_listener_age_years, strip_router_age_hint_tag, years_to_age_band
from storyteller.schemas import StoryRequest

def test_augment_and_strip_roundtrip() -> None:
    raw = 'A mouse named Tom'
    augmented = augment_router_input(raw, '6')
    assert '[Parent provided listener age hint:' in augmented
    assert augmented.startswith(raw)
    assert strip_router_age_hint_tag(augmented) == raw

def test_augment_empty_hint_is_noop() -> None:
    raw = 'Quiet moon story'
    assert augment_router_input(raw, None) == raw
    assert augment_router_input(raw, '   ') == raw

@pytest.mark.parametrize('phrase,expected_years', [('make it for my 5 year old', 5), ('for a 9 years old kid', 9), ('age: 7', 7), ('turning 6 tomorrow', 6), ('about 10 years old', 10), ('no digits here', None)])
def test_parse_listener_age_years(phrase, expected_years) -> None:
    assert parse_listener_age_years(phrase) == expected_years

def test_years_to_age_band() -> None:
    assert years_to_age_band(5) == '5-7'
    assert years_to_age_band(7) == '5-7'
    assert years_to_age_band(8) == '8-10'
    assert years_to_age_band(10) == '8-10'

def test_maybe_retarget_changes_band_and_tags_elements() -> None:
    req = StoryRequest(raw_request='cat story', category='friendship', age_band='5-10', requested_elements=['has a cat'])
    updated, changed = maybe_retarget_request_for_age_feedback(req, 'rewrite for my 6 year old please')
    assert changed is True
    assert updated.age_band == '5-7'
    assert any(('6 years old' in el for el in updated.requested_elements))

def test_maybe_retarget_same_band_no_change() -> None:
    req = StoryRequest(raw_request='x', category='calming', age_band='5-7', requested_elements=[])
    updated, changed = maybe_retarget_request_for_age_feedback(req, 'still for 5 year old')
    assert changed is False
    assert updated.age_band == '5-7'
