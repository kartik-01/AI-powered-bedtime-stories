from __future__ import annotations
import re
from storyteller.schemas import AgeBand, ReadabilityReport, Story
_READING_WPM = 130
_GRADE_BANDS: dict[AgeBand, tuple[float, float]] = {'5-7': (0.0, 4.5), '8-10': (0.5, 7.0), '5-10': (0.5, 6.5)}
_WORD_RE = re.compile("[A-Za-z]+(?:'[A-Za-z]+)?")
_SENTENCE_RE = re.compile('[.!?]+(?:\\s|$)')
_VOWEL_GROUP_RE = re.compile('[aeiouy]+')

def _count_syllables(word: str) -> int:
    w = word.lower()
    if not w:
        return 0
    if w.endswith('e') and (not (len(w) >= 3 and w[-2] not in 'aeiouy' and (w[-3:] in {'ble', 'cle', 'dle', 'fle', 'gle', 'kle', 'ple', 'tle', 'zle'}))):
        w = w[:-1]
    groups = _VOWEL_GROUP_RE.findall(w)
    return max(1, len(groups))

def _count_sentences(text: str) -> int:
    matches = _SENTENCE_RE.findall(text)
    return max(1, len(matches))

def _count_words(text: str) -> list[str]:
    return _WORD_RE.findall(text)

def _flesch_kincaid_grade(text: str) -> tuple[float, float]:
    words = _count_words(text)
    if not words:
        return (0.0, 100.0)
    word_count = len(words)
    sentence_count = _count_sentences(text)
    syllable_count = sum((_count_syllables(w) for w in words))
    words_per_sentence = word_count / sentence_count
    syllables_per_word = syllable_count / word_count
    grade = 0.39 * words_per_sentence + 11.8 * syllables_per_word - 15.59
    ease = 206.835 - 1.015 * words_per_sentence - 84.6 * syllables_per_word
    return (round(grade, 2), round(ease, 2))

def analyze(story: Story, age_band: AgeBand) -> ReadabilityReport:
    body = story.body
    grade, ease = _flesch_kincaid_grade(body)
    minutes = round(story.word_count / _READING_WPM, 1)
    low, high = _GRADE_BANDS[age_band]
    fits = low <= grade <= high
    if fits:
        note = f'Reading level lands in the comfort zone for ages {age_band} (F-K grade {grade:.1f}).'
    elif grade < low:
        note = f"Reading level (F-K grade {grade:.1f}) is a touch easy for ages {age_band} - that's usually fine for bedtime."
    else:
        note = f'Reading level (F-K grade {grade:.1f}) is above the typical comfort zone for ages {age_band}; consider shorter sentences.'
    return ReadabilityReport(flesch_kincaid_grade=grade, flesch_reading_ease=ease, estimated_reading_minutes=minutes, fits_age_band=fits, note=note)
