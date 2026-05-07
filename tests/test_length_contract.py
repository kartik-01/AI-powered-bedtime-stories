from __future__ import annotations
from storyteller.config import STORY_DEFAULTS
from storyteller.length_contract import augment_critiques_for_length, infer_word_goal_from_feedback, narrow_band_from_goal, outline_word_window, parse_word_goal_from_text, resolve_outline_word_range
from storyteller.schemas import Story, StoryOutline
from tests.test_pipeline import _outline_payload

def test_parse_word_goal_variants() -> None:
    assert parse_word_goal_from_text('expand to 900 words') == 900
    assert parse_word_goal_from_text('keep words 150') == 150
    assert parse_word_goal_from_text('word length 1000') == 1000
    assert parse_word_goal_from_text('expand the wordcount to 400') == 400
    assert parse_word_goal_from_text('wordcount to 550') == 550
    assert parse_word_goal_from_text('expand the story to 320 words') == 320

def test_infer_implicit_short_long() -> None:
    mid = (300 + 400) // 2
    assert infer_word_goal_from_feedback('make it shorter please', '5-10') == int(round(mid * 0.55))
    assert infer_word_goal_from_feedback('please expand the story', '5-10') == min(2000, max(400, int(round(mid * 1.75))))

def test_resolve_outline_default_vs_hint() -> None:
    assert resolve_outline_word_range('5-10', None) == (300, 400)
    assert resolve_outline_word_range('5-10', '800 words') == narrow_band_from_goal(800)

def test_augment_length_critique() -> None:
    outline = StoryOutline.model_validate(_outline_payload())
    outline = outline.model_copy(update={'target_word_count': 350})
    story = Story(title='T', body=' '.join(['w'] * 50))
    out = augment_critiques_for_length(story, outline, ['fix ending'])
    assert out[0].startswith('LENGTH (required):')
    lo, _hi = outline_word_window(350)
    assert str(lo) in out[0]
