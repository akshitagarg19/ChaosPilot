from fastapi.testclient import TestClient
from backend.main import app

def test_health():
    with TestClient(app) as client:
        assert client.get('/api/health').json()['database']=='connected'
        assert client.get('/').json()['project']=='ChaosPilot'
        assert len(client.get('/api/scenarios').json())==5
        assert client.get('/api/mock/products/1').status_code==200
        assert client.get('/api/mock/products/1?scenario=outage').status_code==503
