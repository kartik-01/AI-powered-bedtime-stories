from __future__ import annotations
import os
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from storyteller.llm import LLMError, OpenAIClient
from storyteller.pipeline import SafetyBlocked, StorytellerPipeline
load_dotenv()

class GenerateBody(BaseModel):
    story_prompt: str = Field(..., min_length=1, max_length=8000)
    'Free-text story idea (same as CLI first prompt).'

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        app.state.openai = OpenAIClient()
    except LLMError:
        app.state.openai = None
    yield
app = FastAPI(title='Bedtime Storyteller API', description='Multi-agent bedtime story generator (Hippocratic AI take-home).', lifespan=lifespan)
_cors_raw = os.getenv('CORS_ORIGINS', '').strip()
_cors_origins = [o.strip() for o in _cors_raw.split(',') if o.strip()]
if not _cors_origins:
    _cors_origins = ['*']
app.add_middleware(CORSMiddleware, allow_origins=_cors_origins, allow_credentials=False, allow_methods=['*'], allow_headers=['*'])

@app.get('/health')
def health():
    ok = getattr(app.state, 'openai', None) is not None
    return {'status': 'ok', 'openai_configured': ok}

@app.post('/api/v1/stories/generate')
def generate_story(body: GenerateBody):
    client = getattr(app.state, 'openai', None)
    if client is None:
        raise HTTPException(status_code=503, detail='OPENAI_API_KEY is not set. Configure it in App Platform environment.')
    pipeline = StorytellerPipeline(client)
    try:
        final = pipeline.run(body.story_prompt.strip())
    except SafetyBlocked as e:
        raise HTTPException(status_code=422, detail={'blocked': True, 'reason': e.verdict.reason, 'suggested_substitution': e.verdict.suggested_substitution})
    except LLMError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return final.model_dump(mode='json')

@app.get('/')
def root():
    return {'service': 'bedtime-storyteller', 'docs': '/docs', 'health': '/health', 'generate': 'POST /api/v1/stories/generate'}
