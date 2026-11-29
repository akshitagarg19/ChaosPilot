"""Read adapter: identity-based flag assignment (client/server SDK key only)."""
import os
from dataclasses import dataclass
from typing import Optional
from flagsmith import Flagsmith
from flagsmith.models import DefaultFlag

FLAG_NAME = "recovery_strategy"
VALID = {"standard_retry", "exponential_backoff", "circuit_breaker"}
_client: Optional[Flagsmith] = None


@dataclass
class Assignment:
    strategy: Optional[str]
    source: str            # "flagsmith" | "error"  (never silently a default)
    error: Optional[str] = None


def _c() -> Flagsmith:
    global _client
    if _client is None:
        _client = Flagsmith(
            environment_key=os.environ["FLAGSMITH_ENVIRONMENT_KEY"],
            default_flag_handler=lambda name: DefaultFlag(enabled=False, value=None),
            request_timeout_seconds=3,
            enable_local_evaluation=os.getenv("FLAGSMITH_LOCAL_EVAL") == "1",
        )
    return _client


def get_recovery_strategy(user_id: str) -> Assignment:
    try:
        flags = _c().get_identity_flags(identifier=str(user_id))
        f = flags.get_flag(FLAG_NAME)
        if getattr(f, "is_default", False) or not f.enabled:
            return Assignment(None, "error", "flag missing, disabled or default returned")
        if f.value not in VALID:
            return Assignment(None, "error", f"invalid value {f.value!r}")
        return Assignment(f.value, "flagsmith")
    except Exception as e:  # network/SDK errors
        return Assignment(None, "error", f"{type(e).__name__}: {e}")
