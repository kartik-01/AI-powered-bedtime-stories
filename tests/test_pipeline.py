from __future__ import annotations
import json
import pytest
from storyteller.config import PipelineConfig
from storyteller.length_contract import narrow_band_from_goal
from storyteller.pipeline import SafetyBlocked, StorytellerPipeline

def _long_story_body(min_words: int=310) -> str:
    unit = 'Once upon a soft evening, Alice and Bob the cat sat by the window. A tiny glow drifted past, gentle as a breath. They followed it on tiptoe through the quiet garden. The moon smiled while the night grew soft and still. '
    chunks: list[str] = []
    total = 0
    while total < min_words:
        chunks.append(unit)
        total += len(unit.split())
    return ''.join(chunks).strip()

def _outline_payload() -> dict:
    return {'title': 'The Quiet Adventure', 'logline': 'Two friends find a small wonder before bedtime.', 'beats': [{'name': 'hook', 'summary': 'A soft evening begins.', 'emotional_tone': 'warm'}, {'name': 'setup', 'summary': 'Meet the friends.', 'emotional_tone': 'cozy'}, {'name': 'inciting_incident', 'summary': 'A glow appears.', 'emotional_tone': 'curious'}, {'name': 'rising_action', 'summary': 'They follow it gently.', 'emotional_tone': 'playful'}, {'name': 'resolution', 'summary': 'They share the wonder.', 'emotional_tone': 'tender'}, {'name': 'wind_down', 'summary': 'They yawn under the moon.', 'emotional_tone': 'drowsy'}], 'target_word_count': 500, 'vocabulary_ceiling': 'simple words a 7-year-old knows', 'moral_or_takeaway': 'Small wonders are best shared.'}

def _writer_payload(title: str='The Quiet Adventure', *, min_words: int=310) -> dict:
    return {'title': title, 'body': _long_story_body(min_words)}

def _safety_ok() -> dict:
    return {'allowed': True, 'reason': '', 'suggested_substitution': None}

def _safety_block() -> dict:
    return {'allowed': False, 'reason': 'Too intense for bedtime.', 'suggested_substitution': 'Try a gentler version.'}

def _route_payload() -> dict:
    return {'category': 'friendship', 'themes': ['friendship', 'wonder'], 'main_characters': ['Alice', 'Bob the cat'], 'age_band': '5-10', 'requested_elements': ['Alice and Bob are friends'], 'tone_hint': 'warm and gentle'}

def _passing_judge() -> dict:
    return {'age_appropriateness': {'score': 5, 'reason': 'spot on'}, 'narrative_arc': {'score': 5, 'reason': 'all six beats present'}, 'vocabulary_fit': {'score': 4, 'reason': 'well matched'}, 'bedtime_suitability': {'score': 5, 'reason': 'calming wind-down'}, 'emotional_safety': {'score': 5, 'reason': 'no triggers'}, 'originality': {'score': 4, 'reason': 'fresh enough'}, 'adherence_to_request': {'score': 5, 'reason': 'Alice and Bob both present'}, 'overall_score': 4.7, 'critiques': []}

def _failing_judge(overall: float=3.2) -> dict:
    return {'age_appropriateness': {'score': 3, 'reason': 'fine'}, 'narrative_arc': {'score': 3, 'reason': 'muddled middle'}, 'vocabulary_fit': {'score': 3, 'reason': 'ok'}, 'bedtime_suitability': {'score': 2, 'reason': 'ending too lively'}, 'emotional_safety': {'score': 4, 'reason': 'ok'}, 'originality': {'score': 3, 'reason': 'generic'}, 'adherence_to_request': {'score': 4, 'reason': 'covers request'}, 'overall_score': overall, 'critiques': ['Soften the climax', 'End with a calmer paragraph']}

def test_pipeline_exits_on_first_pass(fake_llm) -> None:
    fake_llm.defaults['safety'] = _safety_ok()
    fake_llm.defaults['router'] = _route_payload()
    fake_llm.defaults['outliner'] = _outline_payload()
    fake_llm.defaults['writer'] = _writer_payload()
    fake_llm.defaults['judge'] = _passing_judge()
    pipeline = StorytellerPipeline(fake_llm, config=PipelineConfig(max_refine_iterations=2))
    final = pipeline.run('A story about Alice and Bob the cat.')
    assert final.iterations == 1
    assert final.judge.overall_score == pytest.approx(4.7)
    assert final.story.word_count > 0
    assert fake_llm.call_count('reviser') == 0
    assert fake_llm.call_count('judge') == 1

def test_pipeline_runs_reviser_then_returns_best_at_max_iters(fake_llm) -> None:
    fake_llm.defaults['safety'] = _safety_ok()
    fake_llm.defaults['router'] = _route_payload()
    fake_llm.defaults['outliner'] = _outline_payload()
    fake_llm.queue('writer', _writer_payload())
    fake_llm.queue('judge', _failing_judge(3.2))
    fake_llm.queue('reviser', _writer_payload('Revised v1'))
    fake_llm.queue('judge', _failing_judge(3.6))
    fake_llm.queue('reviser', _writer_payload('Revised v2'))
    fake_llm.queue('judge', _failing_judge(3.8))
    pipeline = StorytellerPipeline(fake_llm, config=PipelineConfig(max_refine_iterations=2))
    final = pipeline.run('A story about Alice and Bob the cat.')
    assert final.iterations == 3
    assert final.story.title == 'Revised v2'
    assert fake_llm.call_count('judge') == 3
    assert fake_llm.call_count('reviser') == 2

def test_pipeline_blocks_unsafe_request(fake_llm) -> None:
    fake_llm.defaults['safety'] = _safety_block()
    pipeline = StorytellerPipeline(fake_llm)
    with pytest.raises(SafetyBlocked) as exc_info:
        pipeline.run('a really intense scary nightmare story for kids')
    assert exc_info.value.verdict.allowed is False
    assert exc_info.value.verdict.suggested_substitution

def test_pipeline_refines_when_scores_pass_but_critiques_remain(fake_llm) -> None:
    fake_llm.defaults['safety'] = _safety_ok()
    fake_llm.defaults['router'] = _route_payload()
    fake_llm.defaults['outliner'] = _outline_payload()
    fake_llm.queue('writer', _writer_payload())
    judge_with_critiques = {'age_appropriateness': {'score': 4, 'reason': 'ok'}, 'narrative_arc': {'score': 5, 'reason': 'ok'}, 'vocabulary_fit': {'score': 4, 'reason': 'ok'}, 'bedtime_suitability': {'score': 4, 'reason': 'ok'}, 'emotional_safety': {'score': 5, 'reason': 'ok'}, 'originality': {'score': 4, 'reason': 'ok'}, 'adherence_to_request': {'score': 5, 'reason': 'ok'}, 'overall_score': 4.4, 'critiques': ['Tighten the second paragraph']}
    fake_llm.queue('judge', judge_with_critiques)
    fake_llm.queue('reviser', _writer_payload('Revised v1'))
    fake_llm.queue('judge', judge_with_critiques)
    fake_llm.queue('reviser', _writer_payload('Revised v2'))
    fake_llm.queue('judge', judge_with_critiques)
    pipeline = StorytellerPipeline(fake_llm, config=PipelineConfig(max_refine_iterations=2))
    final = pipeline.run('A story about Alice and Bob the cat.')
    assert final.iterations == 3
    assert final.story.title == 'Revised v2'
    assert fake_llm.call_count('judge') == 3
    assert fake_llm.call_count('reviser') == 2

def test_run_sets_length_hint_from_prompt(fake_llm) -> None:
    fake_llm.defaults['safety'] = _safety_ok()
    fake_llm.defaults['router'] = _route_payload()
    fake_llm.defaults['outliner'] = _outline_payload()
    fake_llm.defaults['writer'] = _writer_payload()
    fake_llm.defaults['judge'] = _passing_judge()
    for _ in range(3):
        fake_llm.queue('reviser', _writer_payload('Longer draft', min_words=720))
    pipeline = StorytellerPipeline(fake_llm)
    pipeline.run('900 words: a mouse named Pip')
    oc = [c for c in fake_llm.calls if c['agent'] == 'outliner']
    payload = json.loads(oc[0]['user'])
    assert payload['request'].get('length_hint') == '900 words'
    assert payload['target_word_count_range'] == list(narrow_band_from_goal(900))

def test_feedback_word_goal_retries_reviser(fake_llm) -> None:
    fake_llm.defaults['safety'] = _safety_ok()
    fake_llm.defaults['router'] = _route_payload()
    fake_llm.defaults['outliner'] = _outline_payload()
    fake_llm.defaults['writer'] = _writer_payload()
    fake_llm.defaults['judge'] = _passing_judge()
    for _ in range(5):
        fake_llm.queue('reviser', _writer_payload('Still short', min_words=310))
    pipeline = StorytellerPipeline(fake_llm)
    pipeline.run('A story about Alice and Bob.')
    pipeline.apply_user_feedback('expand to 800 words')
    assert fake_llm.call_count('reviser') >= 5

def test_user_feedback_runs_one_revise_and_rejudge(fake_llm) -> None:
    fake_llm.defaults['safety'] = _safety_ok()
    fake_llm.defaults['router'] = _route_payload()
    fake_llm.defaults['outliner'] = _outline_payload()
    fake_llm.defaults['writer'] = _writer_payload()
    fake_llm.defaults['judge'] = _passing_judge()
    fake_llm.queue('reviser', _writer_payload('After feedback'))
    pipeline = StorytellerPipeline(fake_llm)
    pipeline.run('A story about Alice and Bob.')
    final = pipeline.apply_user_feedback('Make Bob a little braver.')
    assert final.story.title == 'After feedback'
    assert fake_llm.call_count('judge') == 2
    assert fake_llm.call_count('reviser') == 1
