from __future__ import annotations
import re
from storyteller.config import FK_GRADE_CEILING_BY_AGE
from storyteller.schemas import JudgeVerdict, ReadabilityReport, Story, StoryOutline, StoryRequest

_SIMPLIFY_PAT = re.compile('(?is)\\bsimplif|\\beasier\\b|\\beveryday\\s+words?\\b|\\bplain(?:er)?\\s+words?\\b|\\breadability\\b|\\bvocabulary(?:\\s+fit)?\\b|\\bsentence\\s+structures?\\b|\\bshorter\\s+sentences?\\b|\\bsimple(?:r)?\\s+(?:language|words?)\\b|\\byounger\\s+readers?\\b|\\bread[- ]aloud|\\bsmooth\\s+read', re.IGNORECASE)


def feedback_requests_simpler_prose(text: str) -> bool:
    if not text or not text.strip():
        return False
    return bool(_SIMPLIFY_PAT.search(text))


def fk_ceiling_for(request: StoryRequest) -> float:
    return FK_GRADE_CEILING_BY_AGE.get(request.age_band, 6.5)


def should_force_simple_redraft(report: ReadabilityReport, ceiling: float) -> bool:
    return not report.fits_age_band or report.flesch_kincaid_grade > ceiling


def readability_audit_payload(current: Story, report: ReadabilityReport, outline: StoryOutline, request: StoryRequest) -> dict[str, object]:
    ceiling = fk_ceiling_for(request)
    return {'flesch_kincaid_grade': report.flesch_kincaid_grade, 'flesch_reading_ease': report.flesch_reading_ease, 'fits_age_band': report.fits_age_band, 'age_band_grade_ceiling': ceiling, 'vocabulary_ceiling_from_outline': outline.vocabulary_ceiling, 'current_word_count': current.word_count, 'outline_target_word_count': outline.target_word_count}


def synthesize_simple_critique(report: ReadabilityReport, ceiling: float) -> str:
    g = report.flesch_kincaid_grade
    return f'SIMPLIFY (required): Draft Flesch-Kincaid grade is {g:.1f}; target ceiling for this band is ~{ceiling:.1f} or lower. Rewrite the FULL body — not polishing — so most sentences are 6–14 words with one comma max. Swap long words for short ones ( journey→trip, shimmering→bright, ventured→went, reunited→joined, delightful→nice, determination→grit/spunk ). Preserve plot, six beats order, dialogue, names, and length_contract. Goal: materially lower syllables per word.'


def _critiques_need_simple_voice(critiques: list[str]) -> bool:
    return any(feedback_requests_simpler_prose(c) for c in critiques)


def augment_critiques_for_readability(report: ReadabilityReport, request: StoryRequest, critiques: list[str], *, vocab_score_hint: int | None=None) -> tuple[list[str], bool]:
    """Prepend SIMPLIFY (required) when parent/judge asks or metrics are off."""
    ceiling = fk_ceiling_for(request)
    out_of_band_metrics = should_force_simple_redraft(report, ceiling)
    text_wants_simple = _critiques_need_simple_voice(critiques)
    judge_vocab_soft = vocab_score_hint is not None and vocab_score_hint <= 3
    fk_still_hard = judge_vocab_soft and report.flesch_kincaid_grade > ceiling
    judge_vocab_low = vocab_score_hint is not None and vocab_score_hint <= 2
    if not (out_of_band_metrics or text_wants_simple or judge_vocab_low or fk_still_hard):
        return (list(critiques), False)
    if any(c.startswith('SIMPLIFY (required):') for c in critiques):
        return (list(critiques), True)
    return ([synthesize_simple_critique(report, ceiling)] + list(critiques), True)


def augment_refine_critiques_after_judge(verdict: JudgeVerdict, report: ReadabilityReport, request: StoryRequest, critiques: list[str]) -> tuple[list[str], bool]:
    return augment_critiques_for_readability(report, request, critiques, vocab_score_hint=verdict.vocabulary_fit.score)
