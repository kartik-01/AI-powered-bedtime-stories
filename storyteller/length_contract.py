from __future__ import annotations
import re
from storyteller.config import StoryDefaults, STORY_DEFAULTS
from storyteller.schemas import Story, StoryOutline

_WORD_GOAL_PATTERNS = (re.compile('(?i)\\b(\\d{1,4})\\s*words?\\b'), re.compile('(?i)\\bwords?\\s*[:-]*\\s*(\\d{1,4})\\b'), re.compile('(?i)\\b(?:word\\s+)?length\\s*[:-]*\\s*(\\d{1,4})(?:\\s*words?)?\\b'), re.compile('(?i)\\b(?:word\\s*count|wordcount)\\s*(?:to|of|=|:)\\s*(\\d{1,4})\\b'), re.compile('(?i)\\b(?:expand|stretch|grow|raise)\\s+(?:the\\s+)?(?:story\\s+)?(?:word\\s*count|wordcount)\\s+to\\s+(\\d{1,4})\\b'), re.compile('(?i)\\b(?:expand|stretch|lengthen|grow)\\s+(?:the\\s+)?(?:story\\s+)?to\\s+(\\d{1,4})\\s*(?:words?|wordcount)?\\b'), re.compile('(?i)\\b(?:expand|stretch)\\s+it\\s+to\\s+(\\d{1,4})\\s*(?:words?)?\\b'))
_IMPLICIT_SHORT = re.compile('(?i)\\b(shorter|shorten|fewer\\s+words?|less\\s+words?|not\\s+so\\s+long|keep\\s+(?:the\\s+)?story\\s+short|short\\s+story|brief\\s+(?:story|version)|trim\\s+(?:it\\s+)?down|cut\\s+(?:it\\s+)?down|make\\s+it\\s+short(?:er)?)\\b')
_IMPLICIT_LONG = re.compile('(?i)\\b(longer|expand(?:\\s+the\\s+story)?|more\\s+words?|make\\s+it\\s+longer|stretch\\s+(?:it\\s+)?out|full\\s+story|much\\s+longer)\\b')
_MIN_GOAL = 50
_MAX_GOAL = 2000


def parse_word_goal_from_text(text: str) -> int | None:
    if not text or not text.strip():
        return None
    picks: list[tuple[int, int]] = []
    for pat in _WORD_GOAL_PATTERNS:
        for m in pat.finditer(text):
            n = int(m.group(1))
            if _MIN_GOAL <= n <= _MAX_GOAL:
                picks.append((m.start(), n))
    if not picks:
        return None
    picks.sort(key=lambda t: t[0])
    return picks[-1][1]


def narrow_band_from_goal(mid: int) -> tuple[int, int]:
    mid = max(_MIN_GOAL, min(_MAX_GOAL, mid))
    lo = max(40, int(round(mid * 0.88)))
    hi = max(lo + 20, int(round(mid * 1.12)))
    return lo, hi


def resolve_outline_word_range(age_band: str, length_hint: str | None, *, defaults: StoryDefaults=STORY_DEFAULTS) -> tuple[int, int]:
    base_lo, base_hi = defaults.get_word_range(age_band)
    if length_hint and length_hint.strip():
        mid = parse_word_goal_from_text(length_hint)
        if mid is not None:
            return narrow_band_from_goal(mid)
    return base_lo, base_hi


def infer_word_goal_from_feedback(text: str, age_band: str, *, defaults: StoryDefaults=STORY_DEFAULTS) -> int | None:
    explicit = parse_word_goal_from_text(text)
    if explicit is not None:
        return explicit
    lo, hi = defaults.get_word_range(age_band)
    mid_default = (lo + hi) // 2
    if _IMPLICIT_SHORT.search(text):
        return max(_MIN_GOAL, int(round(mid_default * 0.55)))
    if _IMPLICIT_LONG.search(text):
        return min(_MAX_GOAL, max(hi, int(round(mid_default * 1.75))))
    return None


def outline_word_window(target_word_count: int, *, low: float=0.85, high: float=1.15) -> tuple[int, int]:
    t = max(1, int(target_word_count))
    lo = max(30, int(round(t * low)))
    hi = int(round(t * high))
    return lo, hi


def length_audit_payload(story: Story, outline: StoryOutline) -> dict[str, object]:
    lo, hi = outline_word_window(outline.target_word_count)
    return {'target_word_count': outline.target_word_count, 'min_acceptable_words': lo, 'max_acceptable_words': hi, 'current_body_word_count': story.word_count}


def augment_critiques_for_length(story: Story, outline: StoryOutline, critiques: list[str]) -> list[str]:
    lo, hi = outline_word_window(outline.target_word_count)
    wc = story.word_count
    extra: list[str] = []
    if wc < lo:
        need = lo - wc
        extra.append(f'LENGTH (required): Body is {wc} words; must be {lo}-{hi} (target {outline.target_word_count}). Add at least {need} words: more dialogue, sensory detail, and one beat per paragraph. Do not return until the band is met.')
    elif wc > hi:
        extra.append(f'LENGTH (required): Body is {wc} words; max {hi} (target {outline.target_word_count}). Trim while keeping all six beats.')
    return extra + list(critiques)
