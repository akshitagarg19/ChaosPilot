from dotenv import load_dotenv
load_dotenv()
import os
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy import text
from backend.config import settings
from backend.database import init_db, seed_scenarios, get_db, Scenario
from backend.schemas import ScenarioResponse
from backend.services.mock_service import MockCatalogueService, ProductNotFound
from backend.services.failure_simulator import DependencyError, SCENARIOS
from backend.routes.experiment_routes import router
@asynccontextmanager
async def lifespan(app):
    init_db(); seed_scenarios(); yield
app=FastAPI(title='ChaosPilot API',version=settings.APP_VERSION,lifespan=lifespan)
@app.get('/')
def root(): return dict(project=settings.APP_NAME,status='running',documentation='/docs')
@app.get('/api/health')
def health(db=Depends(get_db)):
    db.execute(text('SELECT 1'))
    return dict(status='ok',service=settings.APP_NAME,version=settings.APP_VERSION,database='connected')
@app.get('/api/scenarios',response_model=list[ScenarioResponse])
def scenarios(db=Depends(get_db)): return db.query(Scenario).order_by(Scenario.id).all()
@app.get('/api/mock/products/{product_id}')
async def product(product_id:int,scenario:str='healthy',seed:int=42,request_id:str='demo-request'):
    if scenario not in SCENARIOS: raise HTTPException(400,'Invalid scenario')
    try: return dict(success=True,scenario=scenario,product=await MockCatalogueService(scenario,seed).get_product(product_id,request_id))
    except ProductNotFound as e: raise HTTPException(404,str(e))
    except DependencyError as e: raise HTTPException(503,str(e))
app.include_router(router)

from backend.routes.approval_routes import router as approval_router
from backend.routes.agent_routes import router as agent_router
app.include_router(approval_router); app.include_router(agent_router)
app.add_middleware(CORSMiddleware,allow_origins=[o for o in os.getenv('CORS_ORIGINS','http://localhost:5173').split(',') if o],allow_methods=['GET','POST'],allow_headers=['Content-Type','X-Reviewer-Token'])
