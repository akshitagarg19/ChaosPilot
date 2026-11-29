import numpy as np
from backend.experimentation.statistics import wilson
from backend.experimentation.traffic_generator import VARIANTS

def summarize(events):
    result={}
    for variant in VARIANTS:
        rows=[e for e in events if e.variant==variant]
        n=len(rows)
        k=sum(e.success and e.response_valid for e in rows)
        lat=[e.latency_ms for e in rows]
        result[variant]=dict(n=n, valid_successes=k, success_rate=k/n if n else None, error_rate=(n-k)/n if n else None, ci95=wilson(k,n), p50_ms=float(np.percentile(lat,50)) if n else None, p95_ms=float(np.percentile(lat,95)) if n else None, p99_ms=float(np.percentile(lat,99)) if n else None, mean_retries=sum(e.retry_count for e in rows)/n if n else None, mean_dependency_calls=sum(e.dependency_calls for e in rows)/n if n else None, invalid_fallbacks=sum(e.fallback_used and not e.fallback_valid for e in rows))
    return result
