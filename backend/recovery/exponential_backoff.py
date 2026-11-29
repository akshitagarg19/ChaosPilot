import hashlib
import random
from backend.recovery.standard_retry import execute as retry

async def execute(service, product_id, request_id, **kwargs):
    rng = random.Random(int.from_bytes(hashlib.sha256(request_id.encode()).digest()[:8], 'big'))
    return await retry(service, product_id, request_id, delay=lambda n: min(.15, .02*2**(n-1))*rng.uniform(.8,1.2), **kwargs)
