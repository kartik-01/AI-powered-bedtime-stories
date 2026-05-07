from __future__ import annotations
from storyteller.readability_contract import augment_critiques_for_readability, feedback_requests_simpler_prose
from storyteller.schemas import ReadabilityReport, StoryRequest


def test_feedback_detects_parent_and_judge_language() -> None:
    assert feedback_requests_simpler_prose('Consider simplifying vocabulary and sentence structure')
    assert feedback_requests_simpler_prose('use everyday words')
    assert feedback_requests_simpler_prose('Easier read aloud please')
    assert feedback_requests_simpler_prose('easier read-aloud')
    assert not feedback_requests_simpler_prose('make the seal braver')


def test_augment_inserts_simplify_when_fk_hard() -> None:
    req = StoryRequest(raw_request='x', category='friendship', age_band='5-10')
    report = ReadabilityReport(flesch_kincaid_grade=9.0, flesch_reading_ease=60.0, estimated_reading_minutes=2.0, fits_age_band=False, note='')
    out, flag = augment_critiques_for_readability(report, req, ['nice pacing'], vocab_score_hint=None)
    assert flag
    assert out[0].startswith('SIMPLIFY (required):')
    assert '9.0' in out[0]
