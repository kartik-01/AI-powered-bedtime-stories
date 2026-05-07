from __future__ import annotations
from typing import Literal
from pydantic import BaseModel, Field, field_validator
AgeBand = Literal['5-7', '8-10', '5-10']
Category = Literal['adventure', 'friendship', 'fantasy', 'mystery', 'funny', 'calming', 'educational']

class StoryRequest(BaseModel):
    raw_request: str
    category: Category
    themes: list[str] = Field(default_factory=list)
    main_characters: list[str] = Field(default_factory=list)
    age_band: AgeBand = '5-10'
    requested_elements: list[str] = Field(default_factory=list, description='Explicit user constraints we must preserve through revisions.')
    tone_hint: str = 'warm, gentle, bedtime-appropriate'
    length_hint: str | None = Field(default=None, description="Optional parsed length, e.g. '900 words', from the request or parent feedback.")

class SafetyVerdict(BaseModel):
    allowed: bool
    reason: str = ''
    suggested_substitution: str | None = Field(default=None, description='If blocked, a softened request we can offer the user instead.')

class StoryBeat(BaseModel):
    name: Literal['hook', 'setup', 'inciting_incident', 'rising_action', 'resolution', 'wind_down']
    summary: str
    emotional_tone: str

class StoryOutline(BaseModel):
    title: str
    logline: str
    beats: list[StoryBeat]
    target_word_count: int
    vocabulary_ceiling: str = Field(description="Plain-English guidance, e.g. 'simple words a 6-year-old knows'.")
    moral_or_takeaway: str | None = None

    @field_validator('beats')
    @classmethod
    def _exactly_six_beats(cls, beats: list[StoryBeat]) -> list[StoryBeat]:
        if len(beats) != 6:
            raise ValueError(f'outline must have exactly 6 beats, got {len(beats)}')
        expected = ['hook', 'setup', 'inciting_incident', 'rising_action', 'resolution', 'wind_down']
        names = [b.name for b in beats]
        if names != expected:
            raise ValueError(f'beat order must be {expected}, got {names}')
        return beats

class Story(BaseModel):
    title: str
    body: str

    @property
    def word_count(self) -> int:
        return len(self.body.split())

class CriterionScore(BaseModel):
    score: int = Field(ge=1, le=5)
    reason: str

class JudgeVerdict(BaseModel):
    age_appropriateness: CriterionScore
    narrative_arc: CriterionScore
    vocabulary_fit: CriterionScore
    bedtime_suitability: CriterionScore
    emotional_safety: CriterionScore
    originality: CriterionScore
    adherence_to_request: CriterionScore
    overall_score: float = Field(ge=1.0, le=5.0)
    critiques: list[str] = Field(default_factory=list, description='Specific, actionable edits, ranked most important first.')

    def criterion_scores(self) -> dict[str, int]:
        return {'age_appropriateness': self.age_appropriateness.score, 'narrative_arc': self.narrative_arc.score, 'vocabulary_fit': self.vocabulary_fit.score, 'bedtime_suitability': self.bedtime_suitability.score, 'emotional_safety': self.emotional_safety.score, 'originality': self.originality.score, 'adherence_to_request': self.adherence_to_request.score}

    def passes(self, *, threshold: float, min_per_criterion: int, require_no_critiques: bool=True) -> bool:
        if self.overall_score < threshold:
            return False
        if min(self.criterion_scores().values()) < min_per_criterion:
            return False
        if require_no_critiques and len(self.critiques) > 0:
            return False
        return True

class ReadabilityReport(BaseModel):
    flesch_kincaid_grade: float
    flesch_reading_ease: float
    estimated_reading_minutes: float
    fits_age_band: bool
    note: str

class UsageRecord(BaseModel):
    agent: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int

class FinalStory(BaseModel):
    request: StoryRequest
    outline: StoryOutline
    story: Story
    judge: JudgeVerdict
    readability: ReadabilityReport
    iterations: int
    usage: list[UsageRecord]

    @property
    def total_tokens(self) -> int:
        return sum((u.prompt_tokens + u.completion_tokens for u in self.usage))
