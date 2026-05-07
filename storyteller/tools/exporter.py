from __future__ import annotations
import re
from datetime import datetime
from pathlib import Path
from storyteller.formatting import story_markdown
from storyteller.schemas import FinalStory

def _slugify(value: str) -> str:
    slug = re.sub('[^a-z0-9]+', '-', value.lower()).strip('-')
    return slug[:60] or 'story'

def export(final: FinalStory, *, out_dir: Path | str='stories') -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime('%Y%m%d-%H%M%S')
    path = out / f'{_slugify(final.story.title)}-{timestamp}.md'
    judge = final.judge
    scores = judge.criterion_scores()
    score_lines = '\n'.join((f'  {k}: {v}' for k, v in scores.items()))
    frontmatter = f"---\ntitle: {final.story.title!r}\ncategory: {final.request.category}\nage_band: {final.request.age_band}\nthemes: {final.request.themes}\nmain_characters: {final.request.main_characters}\nrequested_elements: {final.request.requested_elements}\nword_count: {final.story.word_count}\nflesch_kincaid_grade: {final.readability.flesch_kincaid_grade:.2f}\nflesch_reading_ease: {final.readability.flesch_reading_ease:.2f}\nestimated_reading_minutes: {final.readability.estimated_reading_minutes}\nrefine_iterations: {final.iterations}\noverall_score: {judge.overall_score:.2f}\ncriterion_scores:\n{score_lines}\ntotal_tokens: {final.total_tokens}\ngenerated_at: {datetime.now().isoformat(timespec='seconds')}\n---\n\n"
    body = story_markdown(final.story.title, final.story.body) + '\n'
    path.write_text(frontmatter + body, encoding='utf-8')
    return path
