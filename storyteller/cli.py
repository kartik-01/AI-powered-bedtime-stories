from __future__ import annotations
import logging
import sys
from dotenv import load_dotenv
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.table import Table
from storyteller.config import PIPELINE
from storyteller.llm import LLMError, OpenAIClient
from storyteller.pipeline import SafetyBlocked, StorytellerPipeline
from storyteller.schemas import FinalStory
from storyteller.formatting import story_markdown
from storyteller.tools.exporter import export

def _configure_logging() -> None:
    logging.basicConfig(level=logging.WARNING, format='%(asctime)s %(levelname)s %(name)s | %(message)s')

def _render_story(console: Console, final: FinalStory) -> None:
    console.print()
    md = story_markdown(final.story.title, final.story.body)
    console.print(Panel(Markdown(md), border_style='cyan', padding=(1, 2), width=min(console.width, 92)))

def _render_judge(console: Console, final: FinalStory) -> None:
    table = Table(title='Judge Rubric', show_header=True, header_style='bold magenta', expand=True)
    table.add_column('Criterion', style='cyan', no_wrap=True)
    table.add_column('Score', justify='center', style='bold')
    table.add_column('Reason')
    judge = final.judge
    rows = [('Age appropriateness', judge.age_appropriateness), ('Narrative arc', judge.narrative_arc), ('Vocabulary fit', judge.vocabulary_fit), ('Bedtime suitability', judge.bedtime_suitability), ('Emotional safety', judge.emotional_safety), ('Originality', judge.originality), ('Adherence to request', judge.adherence_to_request)]
    for name, score in rows:
        table.add_row(name, f'{score.score}/5', score.reason)
    console.print(table)
    console.print(f'[bold]Overall:[/bold] {judge.overall_score:.2f}/5  [dim](pass threshold: {PIPELINE.pass_threshold:.1f})[/dim]')
    if judge.critiques:
        console.print('\n[bold yellow]Outstanding judge critiques:[/bold yellow]')
        for c in judge.critiques:
            console.print(f'  • {c}')

def _render_meta(console: Console, final: FinalStory) -> None:
    r = final.readability
    table = Table.grid(padding=(0, 2))
    table.add_column(style='dim')
    table.add_column()
    table.add_row('Category', final.request.category)
    table.add_row('Age band', final.request.age_band)
    table.add_row('Word count', str(final.story.word_count))
    table.add_row('Reading time', f'~{r.estimated_reading_minutes} min (at 130 wpm read-aloud)')
    table.add_row('Reading level', f'F-K grade {r.flesch_kincaid_grade:.1f}, ease {r.flesch_reading_ease:.0f}')
    table.add_row('Iterations', str(final.iterations))
    table.add_row('Total tokens', str(final.total_tokens))
    console.print(Panel(table, title='Story details', border_style='green'))
    console.print(f'[dim]{r.note}[/dim]')

def _maybe_export(console: Console, final: FinalStory) -> None:
    if Confirm.ask('\nSave the story to a Markdown file?', default=True):
        path = export(final)
        console.print(f'[green]Saved[/green] {path}')

def run() -> int:
    _configure_logging()
    load_dotenv()
    console = Console()
    console.print(Panel('[bold]Bedtime Storyteller[/bold]\n[dim]Multi-agent pipeline: route -> safety -> outline -> write -> judge -> refine[/dim]', border_style='cyan'))
    try:
        request = Prompt.ask('What kind of bedtime story would you like?', default='A story about a girl named Alice and her best friend Bob, who happens to be a cat.')
    except (EOFError, KeyboardInterrupt):
        console.print('\n[dim]Goodnight.[/dim]')
        return 0
    try:
        client = OpenAIClient()
    except LLMError as e:
        console.print(f'[red]Error:[/red] {e}')
        return 2

    def progress(msg: str) -> None:
        console.print(f'[dim]> {msg}[/dim]')
    pipeline = StorytellerPipeline(client, progress=progress)
    try:
        final = pipeline.run(request)
    except SafetyBlocked as blocked:
        console.print(Panel(f'[yellow]This request needs a softer angle.[/yellow]\n\n{blocked.verdict.reason}\n\n[bold]Try:[/bold] {blocked.verdict.suggested_substitution}', title='Safety check', border_style='yellow'))
        return 1
    except LLMError as e:
        console.print(f'[red]LLM error:[/red] {e}')
        return 2
    _render_story(console, final)
    _render_meta(console, final)
    _render_judge(console, final)
    final = _feedback_loop(console, pipeline, final)
    _maybe_export(console, final)
    console.print('\n[dim]Sleep well.[/dim]')
    return 0

def _feedback_loop(console: Console, pipeline: StorytellerPipeline, final: FinalStory) -> FinalStory:
    rounds = 0
    while rounds < PIPELINE.max_feedback_rounds:
        if not Confirm.ask('\nWant any changes?', default=False):
            break
        feedback = Prompt.ask("What would you like to change? (e.g. 'make Bob braver', 'shorter', 'more about the moon')")
        if not feedback.strip():
            break
        try:
            final = pipeline.apply_user_feedback(feedback.strip())
        except LLMError as e:
            console.print(f'[red]Revision failed:[/red] {e}')
            break
        _render_story(console, final)
        _render_meta(console, final)
        _render_judge(console, final)
        rounds += 1
    return final
if __name__ == '__main__':
    sys.exit(run())
