import os
from fastapi import Header, HTTPException


def reviewer(x_reviewer_token: str = Header(default="")) -> str:
    """REVIEWER_TOKENS='alice:tok1,bob:tok2' (server-side only)."""
    pairs = [p.split(":", 1) for p in os.getenv("REVIEWER_TOKENS", "").split(",") if ":" in p]
    for name, tok in pairs:
        if tok and x_reviewer_token == tok: return name
    raise HTTPException(401, "authorised reviewer token required")
