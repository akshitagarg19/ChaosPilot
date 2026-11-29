import asyncio
import time
from backend.recovery.fallback import Cache
from backend.services.failure_simulator import DependencyError
from backend.services.mock_service import validate_product

class CircuitBreaker:
    def __init__(self, threshold=3, cooldown=.15, cache=None):
        self.threshold = threshold
        self.cooldown = cooldown
        self.cache = cache if cache is not None else Cache()
        self.failures = 0
        self.opened = None
        self.probing = False

    async def execute(self, service, product_id, request_id, timeout=.5):
        start = time.monotonic()
        r = dict(success=False, response_valid=False, retry_count=0, dependency_calls=0, fallback_used=False, fallback_valid=None, error_type='circuit_open')
        allowed = self.opened is None or (not self.probing and start-self.opened >= self.cooldown)
        if allowed:
            probe = self.opened is not None
            if probe: self.probing = True
            r['dependency_calls'] = 1
            try:
                async with asyncio.timeout(timeout):
                    value = await service.get_product(product_id, request_id)
                if not validate_product(value, product_id): raise DependencyError('invalid response')
                self.cache.put(product_id, value)
                self.failures = 0
                self.opened = None
                r.update(success=True, response_valid=True, error_type=None)
            except (DependencyError, TimeoutError):
                self.failures += 1
                if probe or self.failures >= self.threshold: self.opened = time.monotonic()
                r['error_type'] = 'dependency_failure'
            finally:
                if probe: self.probing = False
        if not r['success'] and time.monotonic()-start < timeout:
            value = self.cache.get(product_id)
            if value is not None:
                r.update(success=True, response_valid=True, fallback_used=True, fallback_valid=True, error_type=None)
        r['latency_ms'] = (time.monotonic()-start)*1000
        return r
