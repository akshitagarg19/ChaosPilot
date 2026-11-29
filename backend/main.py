from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import (
    init_db,
    get_db,
    seed_scenarios,
    Scenario
)
from backend.schemas import ScenarioResponse

from backend.services.mock_service import (
    MockCatalogueService,
    ProductNotFound
)

from backend.services.failure_simulator import (
    DependencyError,
    SCENARIOS
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    seed_scenarios()
    yield


app = FastAPI(
    title="ChaosPilot API",
    description=(
        "AI-powered resilience experimentation "
        "and safe feature flag rollout engine."
    ),
    version=settings.APP_VERSION,
    lifespan=lifespan
)


@app.get("/")
def root():
    return {
        "project": settings.APP_NAME,
        "status": "running",
        "documentation": "/docs"
    }


@app.get("/api/health")
def health_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))

    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "database": "connected"
    }


@app.get(
    "/api/scenarios",
    response_model=list[ScenarioResponse]
)
def get_scenarios(db: Session = Depends(get_db)):
    return db.query(Scenario).order_by(Scenario.id).all()


@app.get("/api/mock/products/{product_id}")
async def get_mock_product(
    product_id: int,
    scenario: str = "healthy",
    seed: int = 42,
    request_id: str = "demo-request"
):
    if scenario not in SCENARIOS:
        raise HTTPException(
            status_code=400,
            detail="Invalid scenario"
        )

    service = MockCatalogueService(
        scenario=scenario,
        seed=seed
    )

    try:
        product = await service.get_product(
            product_id,
            request_id
        )

        return {
            "success": True,
            "scenario": scenario,
            "product": product
        }

    except ProductNotFound as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

    except DependencyError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error)
        )