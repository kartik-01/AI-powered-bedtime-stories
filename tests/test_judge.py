from __future__ import annotations
import pytest
from storyteller.schemas import CriterionScore, JudgeVerdict

def _verdict(scores: dict[str, int], overall: float, critiques=None) -> JudgeVerdict:
    return JudgeVerdict(age_appropriateness=CriterionScore(score=scores['age'], reason='ok'), narrative_arc=CriterionScore(score=scores['arc'], reason='ok'), vocabulary_fit=CriterionScore(score=scores['vocab'], reason='ok'), bedtime_suitability=CriterionScore(score=scores['bed'], reason='ok'), emotional_safety=CriterionScore(score=scores['safety'], reason='ok'), originality=CriterionScore(score=scores['orig'], reason='ok'), adherence_to_request=CriterionScore(score=scores['adh'], reason='ok'), overall_score=overall, critiques=critiques or [])

@pytest.mark.parametrize('overall,scores,critiques,expected', [(4.5, dict(age=5, arc=4, vocab=4, bed=5, safety=5, orig=4, adh=5), [], True), (4.5, dict(age=5, arc=4, vocab=4, bed=5, safety=5, orig=4, adh=5), ['fix x'], False), (3.8, dict(age=4, arc=4, vocab=4, bed=4, safety=4, orig=4, adh=4), [], False), (4.2, dict(age=5, arc=4, vocab=4, bed=2, safety=5, orig=4, adh=5), [], False), (4.0, dict(age=3, arc=4, vocab=4, bed=4, safety=4, orig=4, adh=5), [], True)])
def test_passes_gates_overall_floor_and_critiques(overall, scores, critiques, expected) -> None:
    verdict = _verdict(scores, overall, critiques)
    assert verdict.passes(threshold=4.0, min_per_criterion=3, require_no_critiques=True) is expected

def test_passes_relaxes_critiques_on_final_attempt() -> None:
    verdict = _verdict(dict(age=4, arc=4, vocab=4, bed=4, safety=4, orig=3, adh=4), 4.0, critiques=['minor nit'])
    assert verdict.passes(threshold=4.0, min_per_criterion=3, require_no_critiques=False) is True

def test_criterion_scores_round_trip() -> None:
    verdict = _verdict(dict(age=5, arc=4, vocab=4, bed=5, safety=5, orig=3, adh=5), 4.5)
    assert verdict.criterion_scores() == {'age_appropriateness': 5, 'narrative_arc': 4, 'vocabulary_fit': 4, 'bedtime_suitability': 5, 'emotional_safety': 5, 'originality': 3, 'adherence_to_request': 5}
