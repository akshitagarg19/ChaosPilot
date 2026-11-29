from fastapi import FastAPI

app = FastAPI(
    title="ChaosPilot API",
    description=(
        "AI-powered resilience experimentation "
        "and safe feature flag rollout engine."
    ),
    version="0.1.0"
)


@app.get("/")
def root():
    return {
        "project": "ChaosPilot",
        "status": "running",
        "documentation": "/docs"
    }


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "service": "ChaosPilot",
        "version": "0.1.0"
    }