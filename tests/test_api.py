from __future__ import annotations
from fastapi.testclient import TestClient
from api.main import app

def test_health_and_root() -> None:
    with TestClient(app) as client:
        r = client.get('/health')
        assert r.status_code == 200
        data = r.json()
        assert data['status'] == 'ok'
        assert 'openai_configured' in data
        r2 = client.get('/')
        assert r2.status_code == 200
        assert r2.json()['service'] == 'bedtime-storyteller'
