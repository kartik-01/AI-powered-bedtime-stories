from __future__ import annotations
import json
from storyteller.config import FK_GRADE_CEILING_BY_AGE
from storyteller.length_contract import outline_word_window
from storyteller.llm import LLMClient, load_prompt, parse_json_response
from storyteller.schemas import CriterionScore, JudgeVerdict, ReadabilityReport, Story, StoryOutline, StoryRequest, UsageRecord
_AGENT = 'judge'
_SYSTEM = load_prompt('judge')

def _clamp_verdict_length(verdict: JudgeVerdict, story: Story, outline: StoryOutline) -> JudgeVerdict:
    lo, hi = outline_word_window(outline.target_word_count)
    wc = story.word_count
    if lo <= wc <= hi:
        return verdict
    critiques = list(verdict.critiques)
    msg = f'LENGTH: Draft is {wc} words; required band is {lo}-{hi} (target {outline.target_word_count}). {"Expand" if wc < lo else "Trim"} until the count fits.'
    if not any((c.startswith('LENGTH') for c in critiques[:3])):
        critiques.insert(0, msg)
    adh = verdict.adherence_to_request
    patched = CriterionScore(score=min(adh.score, 2), reason=f'Word count {wc} is outside {lo}-{hi} (target {outline.target_word_count}).')
    return verdict.model_copy(update={'adherence_to_request': patched, 'critiques': critiques, 'overall_score': min(float(verdict.overall_score), 3.85)})

def judge(client: LLMClient, request: StoryRequest, outline: StoryOutline, story: Story, readability: ReadabilityReport) -> tuple[JudgeVerdict, UsageRecord]:
    fk_ceiling = FK_GRADE_CEILING_BY_AGE.get(request.age_band, 6.5)
    lo, hi = outline_word_window(outline.target_word_count)
    user_payload = {'request': request.model_dump(), 'outline': outline.model_dump(), 'draft': story.model_dump(), 'readability': {'flesch_kincaid_grade': readability.flesch_kincaid_grade, 'flesch_reading_ease': readability.flesch_reading_ease, 'fits_age_band': readability.fits_age_band, 'age_band_grade_ceiling': fk_ceiling}, 'word_count': story.word_count, 'target_word_count': outline.target_word_count, 'acceptable_body_word_range': {'min': lo, 'max': hi}}
    result = client.complete(agent=_AGENT, system=_SYSTEM, user=json.dumps(user_payload, indent=2), temperature=0.0, max_tokens=900, json_mode=True)
    parsed = parse_json_response(result.content, JudgeVerdict, agent=_AGENT)
    parsed = _clamp_verdict_length(parsed, story, outline)
    parsed = _align_vocab_score_with_metrics(parsed, readability, fk_ceiling)
    return (parsed, result.usage)


def _align_vocab_score_with_metrics(verdict: JudgeVerdict, readability_read: ReadabilityReport, fk_ceiling: float) -> JudgeVerdict:
    """If deterministic F-K is in-range for the band, do not leave vocabulary_fit stuck at harsh 1–2."""
    v = verdict.vocabulary_fit
    if readability_read.fits_age_band:
        if v.score < 4:
            nv = CriterionScore(score=max(v.score, 4), reason=f'F-K grade {readability_read.flesch_kincaid_grade:.1f} lands in the target band ({fk_ceiling:.1f} ceiling); readability matches simplified read-aloud level despite any stiff phrasing. {v.reason}')
            ov = float(verdict.overall_score)
            return verdict.model_copy(update={'vocabulary_fit': nv, 'overall_score': min(5.0, max(ov, ov + 0.35))})
    elif readability_read.flesch_kincaid_grade <= fk_ceiling + 2 and v.score <= 2:
        nv = CriterionScore(score=3, reason=f'Draft sits near the ceiling (F-K {readability_read.flesch_kincaid_grade:.1f} vs {fk_ceiling:.1f}); borderline—not dense essay prose. Bump if parent asked for simpler still. {v.reason}')
        ov = float(verdict.overall_score)
        return verdict.model_copy(update={'vocabulary_fit': nv, 'overall_score': min(5.0, max(ov, ov + 0.18))})
    return verdict
