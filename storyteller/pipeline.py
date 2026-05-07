from __future__ import annotations
import logging
from dataclasses import dataclass, field
from typing import Callable, TypeVar
from storyteller.age_context import maybe_retarget_request_for_age_feedback
from storyteller.agents import judge as judge_mod
from storyteller.agents import outliner, reviser, router, safety, writer
from storyteller.config import FK_GRADE_CEILING_BY_AGE, PIPELINE, PipelineConfig
from storyteller.length_contract import augment_critiques_for_length, infer_word_goal_from_feedback, narrow_band_from_goal, outline_word_window, parse_word_goal_from_text
from storyteller.readability_contract import augment_critiques_for_readability, augment_refine_critiques_after_judge, feedback_requests_simpler_prose
from storyteller.llm import LLMClient
from storyteller.schemas import FinalStory, JudgeVerdict, ReadabilityReport, SafetyVerdict, Story, StoryOutline, StoryRequest, UsageRecord
from storyteller.tools import readability
logger = logging.getLogger('storyteller.pipeline')
_T = TypeVar('_T')

class SafetyBlocked(RuntimeError):

    def __init__(self, verdict: SafetyVerdict) -> None:
        super().__init__(verdict.reason)
        self.verdict = verdict
ProgressCallback = Callable[[str], None]

def _noop(_msg: str) -> None:
    return None

@dataclass
class _RunState:
    usage: list[UsageRecord] = field(default_factory=list)
    iterations: int = 0
    request: StoryRequest | None = None
    outline: StoryOutline | None = None
    story: Story | None = None
    judge: JudgeVerdict | None = None
    readability: ReadabilityReport | None = None

class StorytellerPipeline:

    def __init__(self, client: LLMClient, *, config: PipelineConfig=PIPELINE, progress: ProgressCallback=_noop) -> None:
        self._client = client
        self._config = config
        self._progress = progress
        self._state = _RunState()

    def run(self, raw_request: str) -> FinalStory:
        self._state = _RunState()
        self._safety_gate(raw_request)
        self._route(raw_request.strip())
        self._plan_and_draft()
        self._refine_loop()
        return self._build_final()

    def apply_user_feedback(self, feedback: str) -> FinalStory:
        if self._state.story is None or self._state.outline is None:
            raise RuntimeError('apply_user_feedback called before run()')
        self._progress('Applying your feedback...')
        base_req = self._must(self._state.request)
        req, listener_retarget = maybe_retarget_request_for_age_feedback(base_req, feedback)
        outline_obj = self._must(self._state.outline)
        word_goal = infer_word_goal_from_feedback(feedback, req.age_band)
        if word_goal:
            lo, hi = narrow_band_from_goal(word_goal)
            midpoint = (lo + hi) // 2
            outline_obj = outline_obj.model_copy(update={'target_word_count': midpoint})
            self._state.outline = outline_obj
            req = req.model_copy(update={'length_hint': f'{word_goal} words'})
        self._state.request = req
        critiques: list[str] = [feedback]
        if listener_retarget:
            critiques.insert(0, f'The listening child should now match age band `{req.age_band}` (younger: shorter sentences and simpler words; older: richer vocabulary but still bedtime-calm). Re-align the prose.')
        outline_final = self._must(self._state.outline)
        simplify_ask = feedback_requests_simpler_prose(feedback)
        max_passes = (5 if word_goal is not None else 4 if simplify_ask else 1)
        ceiling_r = FK_GRADE_CEILING_BY_AGE.get(req.age_band, 6.5)
        for pass_idx in range(max_passes):
            if pass_idx and word_goal:
                self._progress('Adjusting length to match your word goal...')
            elif pass_idx and simplify_ask:
                self._progress('Simplifying wording again...')
            report_pre = readability.analyze(self._state.story, req.age_band)
            merged_len = augment_critiques_for_length(self._state.story, outline_final, list(critiques))
            critiques_augmented, _had_simple = augment_critiques_for_readability(report_pre, req, merged_len, vocab_score_hint=None)
            new_story, usage = reviser.revise(self._client, request=req, outline=outline_final, current=self._state.story, critiques=critiques_augmented)
            self._state.story = new_story
            self._state.usage.append(usage)
            self._state.iterations += 1
            report_after = readability.analyze(new_story, req.age_band)
            lo, hi = outline_word_window(outline_final.target_word_count)
            in_len_band = lo <= new_story.word_count <= hi
            fk_ok_simple = report_after.fits_age_band or report_after.flesch_kincaid_grade <= ceiling_r
            if word_goal is None and simplify_ask and fk_ok_simple:
                break
            if word_goal is not None and (not simplify_ask) and in_len_band:
                break
            if word_goal is not None and simplify_ask and in_len_band and fk_ok_simple:
                break
        self._progress('Re-grading the revised draft...')
        request = req
        report = readability.analyze(self._state.story, request.age_band)
        self._state.readability = report
        new_judge, j_usage = judge_mod.judge(self._client, request=request, outline=self._state.outline, story=self._state.story, readability=report)
        self._state.judge = new_judge
        self._state.usage.append(j_usage)
        return self._build_final()

    def _safety_gate(self, raw_request: str) -> None:
        self._progress('Checking the request is bedtime-safe...')
        verdict, usage = safety.review(self._client, raw_request)
        if usage is not None:
            self._state.usage.append(usage)
        if not verdict.allowed:
            raise SafetyBlocked(verdict)

    def _route(self, raw_request: str) -> None:
        self._progress('Understanding what kind of story you want...')
        request, usage = router.route(self._client, raw_request)
        wg = parse_word_goal_from_text(request.raw_request)
        if wg:
            request = request.model_copy(update={'length_hint': f'{wg} words'})
        self._state.request = request
        self._state.usage.append(usage)
        logger.info('routed: category=%s age_band=%s characters=%s', request.category, request.age_band, request.main_characters)

    def _plan_and_draft(self) -> None:
        request = self._must(self._state.request)
        self._progress('Outlining a six-beat story arc...')
        outline_obj, o_usage = outliner.outline(self._client, request)
        self._state.outline = outline_obj
        self._state.usage.append(o_usage)
        self._progress('Writing the first draft...')
        story, w_usage = writer.write(self._client, request, outline_obj)
        self._state.story = story
        self._state.usage.append(w_usage)
        self._state.iterations = 1

    def _refine_loop(self) -> None:
        request = self._must(self._state.request)
        outline_obj = self._must(self._state.outline)
        story = self._must(self._state.story)
        cfg = self._config
        for attempt in range(cfg.max_refine_iterations + 1):
            report = readability.analyze(story, request.age_band)
            self._state.readability = report
            self._progress(f'Judging draft (iteration {attempt + 1})...')
            verdict, j_usage = judge_mod.judge(self._client, request=request, outline=outline_obj, story=story, readability=report)
            self._state.judge = verdict
            self._state.usage.append(j_usage)
            on_last_attempt = attempt == cfg.max_refine_iterations
            if verdict.passes(threshold=cfg.pass_threshold, min_per_criterion=cfg.min_criterion_score, require_no_critiques=not on_last_attempt):
                logger.info('story passed at iteration %d (overall=%.2f, fk=%.1f, words=%d)', attempt + 1, verdict.overall_score, report.flesch_kincaid_grade, story.word_count)
                return
            if on_last_attempt:
                logger.info('max iterations reached; returning best draft (overall=%.2f)', verdict.overall_score)
                return
            merged = augment_critiques_for_length(story, outline_obj, list(verdict.critiques))
            revised_critiques, _sf = augment_refine_critiques_after_judge(verdict, report, request, merged)
            self._progress(f'Revising based on {len(revised_critiques)} judge note(s)...')
            story, r_usage = reviser.revise(self._client, request=request, outline=outline_obj, current=story, critiques=revised_critiques)
            self._state.story = story
            self._state.usage.append(r_usage)
            self._state.iterations += 1

    def _build_final(self) -> FinalStory:
        request = self._must(self._state.request)
        outline_obj = self._must(self._state.outline)
        story = self._must(self._state.story)
        verdict = self._must(self._state.judge)
        report = self._state.readability or readability.analyze(story, request.age_band)
        return FinalStory(request=request, outline=outline_obj, story=story, judge=verdict, readability=report, iterations=self._state.iterations, usage=list(self._state.usage))

    @staticmethod
    def _must(value: _T | None) -> _T:
        if value is None:
            raise RuntimeError('pipeline state missing — stage called out of order')
        return value
