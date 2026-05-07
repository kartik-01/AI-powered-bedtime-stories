from __future__ import annotations
import re

_DIALOGUE_BREAK = re.compile('(?<=[.!?…])\\s+(?=["\'\\u201c\\u2018])')

def split_body_for_display(body: str) -> list[str]:
    """Split story body into blocks for markdown display (paragraphs + dialogue breaks)."""
    t = body.replace('\r\n', '\n').strip()
    if not t:
        return []
    paras = [p.strip() for p in re.split(r'\n\s*\n+', t) if p.strip()]
    blocks: list[str] = []
    for p in paras:
        parts = _DIALOGUE_BREAK.split(p)
        if len(parts) == 1:
            blocks.append(parts[0].strip())
        else:
            blocks.extend((c.strip() for c in parts if c.strip()))
    return blocks

def story_markdown(title: str, body: str) -> str:
    """Build markdown for CLI/export: title, blank line, then spaced paragraphs; dialogue lines blockquoted when short."""
    lines: list[str] = [f'# {title}', '']
    for block in split_body_for_display(body):
        if _is_standalone_dialogue(block):
            quote = block.strip()
            lines.append(f'> {quote}')
        else:
            lines.append(block)
        lines.append('')
    return '\n'.join(lines).rstrip()

def _is_standalone_dialogue(s: str) -> bool:
    t = s.strip()
    if len(t) > 220 or len(t.split()) > 45:
        return False
    return t.startswith(('"', '\u201c', "'", '\u2018')) and t.endswith(('"', '\u201d', "'", '\u2019'))
