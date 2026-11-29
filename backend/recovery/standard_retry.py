import asyncio
import time
from backend.services.failure_simulator import DependencyError
from backend.services.mock_service import validate_product

async def execute(service, product_id, request_id, delay=lambda n: .02, timeout=.5, attempts=4):
    start = time.monotonic()
    result = dict(success=False, response_valid=False, retry_count=0, dependency_calls=0, fallback_used=False, fallback_valid=None, error_type=None)
    try:
        async with asyncio.timeout(timeout):
            for n in range(attempts):
                if n:
                    await asyncio.sleep(delay(n))
                    result['retry_count'] += 1
                result['dependency_calls'] += 1
                try:
                    value = await service.get_product(product_id, request_id, n)
                except DependencyError:
                    result['error_type'] = 'dependency_failure'
                    continue
                valid = validate_product(value, product_id)
                result.update(success=True, response_valid=valid, error_type=None if valid else 'invalid_response')
                break
    except TimeoutError:
        result['error_type'] = 'timeout'
    result['latency_ms'] = (time.monotonic()-start)*1000
    return result
