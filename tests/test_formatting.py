from __future__ import annotations
from storyteller.formatting import split_body_for_display, story_markdown

def test_split_preserves_double_newlines() -> None:
    body = 'First block.\n\nSecond block.'
    assert split_body_for_display(body) == ['First block.', 'Second block.']

def test_story_markdown_title_and_spacing() -> None:
    md = story_markdown('Moon Tale', 'One.\n\nTwo.')
    assert md.startswith('# Moon Tale')
    assert '\n\nOne.\n\n' in md or md.count('\n') >= 3

def test_dialogue_split_after_period() -> None:
    body = 'She smiled. "Hello there," said Pip.'
    blocks = split_body_for_display(body)
    assert len(blocks) == 2
