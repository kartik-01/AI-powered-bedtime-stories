from __future__ import annotations
from dataclasses import dataclass
MODEL: str = 'gpt-3.5-turbo'

@dataclass(frozen=True)
class PipelineConfig:
    pass_threshold: float = 4.0
    min_criterion_score: int = 3
    max_refine_iterations: int = 2
    max_feedback_rounds: int = 2
    default_temperature: float = 0.4
    default_max_tokens: int = 1500

@dataclass(frozen=True)
class StoryDefaults:
    word_count_by_age: dict[str, tuple[int, int]] | None = None

    def get_word_range(self, age_band: str) -> tuple[int, int]:
        if self.word_count_by_age and age_band in self.word_count_by_age:
            return self.word_count_by_age[age_band]
        return (450, 700)
PIPELINE = PipelineConfig()
STORY_DEFAULTS = StoryDefaults(word_count_by_age={'5-7': (280, 380), '8-10': (320, 450), '5-10': (300, 400)})
FK_GRADE_CEILING_BY_AGE: dict[str, float] = {'5-7': 4.5, '8-10': 7.0, '5-10': 6.5}
