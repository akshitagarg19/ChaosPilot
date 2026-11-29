import hashlib
import random

VARIANTS = ('standard_retry', 'exponential_backoff', 'circuit_breaker')

def workload(seed, count):
    rng = random.Random(seed)
    return [(f'user-{seed}-{i}', rng.randint(1,5)) for i in range(count)]

def local_assignment(user_id):
    bucket = int(hashlib.sha256(user_id.encode()).hexdigest(),16)%100
    return VARIANTS[0 if bucket < 34 else 1 if bucket < 67 else 2]
