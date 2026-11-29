import asyncio
from backend.recovery.standard_retry import execute
from backend.recovery.circuit_breaker import CircuitBreaker
from backend.recovery.fallback import Cache
from backend.services.mock_service import MockCatalogueService, PRODUCTS

def test_retry_limit():
    r=asyncio.run(execute(MockCatalogueService('outage'),1,'x',attempts=2))
    assert not r['success'] and r['dependency_calls']==2

def test_stale_cache():
    c=Cache(ttl=-1); c.put(1,PRODUCTS[1]); assert c.get(1) is None

def test_breaker_fallback():
    b=CircuitBreaker(threshold=1); b.cache.put(1,PRODUCTS[1])
    async def run():
        a=await b.execute(MockCatalogueService('outage'),1,'a')
        r=await b.execute(MockCatalogueService('outage'),1,'b')
        assert a['fallback_valid'] and r['dependency_calls']==0
    asyncio.run(run())
