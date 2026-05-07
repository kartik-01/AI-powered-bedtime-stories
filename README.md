# AI Powered Bedtime Storyteller

Takes whatever the parent types in plain English and walks it through a small agent chain: safety check → classify the ask -> outline a six-beat arc -> draft -> judge on a rubric -> revise until it’s passable or caps out. Ages 5–10, model is `gpt-3.5-turbo` end-to-end.

There’s also a thin FastAPI wrapper if you don’t want the terminal UI.


## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate   # .venv\Scripts\activate on Windows
pip install -r requirements.txt
```

Put `OPENAI_API_KEY` in a `.env` file in the repo root (same place as `main.py`). The app picks it up via `python-dotenv`.

CLI:

```bash
python main.py
```

API:

```bash
uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```

Generate with `POST /api/v1/stories/generate`, body roughly `{"story_prompt": "…"}`. Swagger is at `/docs`.

Tests (fake LLM, no network):

```bash
pytest tests/ -q
```


## Diagram

User, storyteller agents, readability (F–K computed before each judge pass), judge, reviser in a loop, then optional feedback round that hits the reviser again and re-judges.

```mermaid
flowchart TD
    subgraph inputs [User]
        Parent["Parent<br/>story idea + feedback"]
    end

    Parent --> CLI["CLI / API"]
    CLI --> Safety["Safety<br/>regex + LLM gate"]
    Safety -->|blocked| Refuse["Refusal + softer suggestion"]
    Safety -->|ok| Router["Router<br/>structured request"]
    Router --> Outliner["Outliner<br/>6-beat arc + length target"]
    Outliner --> Writer["Writer<br/>first draft prose"]

    Writer --> FK["Readability<br/>Flesch-Kincaid"]
    FK --> Judge["Judge<br/>scores + critiques"]

    Judge -->|pass| Present["Output + rubric + export"]
    Judge -->|fix it| Revise["Reviser"]

    Revise --> FK

    Present --> WantMore{"More changes?"}
    WantMore -->|yes| FeedbackRev["Reviser (parent feedback)"]
    FeedbackRev --> FK2["Readability"]
    FK2 --> Judge2["Judge"]
    Judge2 --> Present
```


## Where things live

- `storyteller/pipeline.py` — wiring, refine loop, feedback path  
- `storyteller/agents/` — Safety, Router, Outliner, Writer, Judge, Reviser  
- `storyteller/prompts/` — markdown system prompts  
- `storyteller/length_contract.py`, `readability_contract.py` — numeric targets + mandatory critique prefixes for the reviser  
- `api/main.py` — HTTP generate  
- `tests/` — mostly pipeline + stubs  
