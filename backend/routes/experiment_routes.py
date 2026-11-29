import os
from threading import Lock
from fastapi import APIRouter, HTTPException, BackgroundTasks, Query
from backend.database import SessionLocal, Experiment, RequestEvent
from backend.schemas import ExperimentCreate, ExperimentResponse, RequestEventResponse
from backend.experimentation.experiment_engine import create_experiment, run_experiment, get_experiment_status, get_experiment_results, get_recommendation

from backend.experimentation import runner

router=APIRouter(prefix='/api/experiments',tags=['experiments'])
lock=Lock()

def found(value):
    if value is None: raise HTTPException(404,'Experiment not found')
    return value

@router.post('',status_code=201)
def create(config:ExperimentCreate):
    try: return {'experiment_id':create_experiment(config.model_dump())}
    except ValueError as e: raise HTTPException(400,str(e))

@router.get('',response_model=list[ExperimentResponse])
def listing():
    with SessionLocal() as db: return db.query(Experiment).all()

@router.get('/{experiment_id}',response_model=ExperimentResponse)
def detail(experiment_id:str):
    with SessionLocal() as db: return found(db.get(Experiment,experiment_id))

@router.post('/{experiment_id}/approve-local')
def approve_local(experiment_id:str):
    # Development-only; disabled unless ENABLE_LOCAL_APPROVAL=1. Never authorizes a Flagsmith run.
    if os.getenv('ENABLE_LOCAL_APPROVAL')!='1': raise HTTPException(404,'Not found')
    with lock, SessionLocal() as db:
        e=found(db.get(Experiment,experiment_id))
        if e.status!='draft' or e.configuration.get('assignment_source')!='local': raise HTTPException(409,'Not a local draft')
        e.flag_snapshot={'source':'local','allocation':[34,33,33]}; e.status='approved'; db.commit()
        return {'status':'approved','source':'local'}

@router.post('/{experiment_id}/run',status_code=202)
def run(experiment_id:str,tasks:BackgroundTasks):
    try: runner.queue(experiment_id,allow_flagsmith=False)
    except LookupError: raise HTTPException(404,'Experiment not found')
    except runner.RunError as e: raise HTTPException(409,str(e))
    tasks.add_task(runner.execute,experiment_id)
    return {'experiment_id':experiment_id,'status':'queued'}

@router.get('/{experiment_id}/status')
def status(experiment_id:str): return found(get_experiment_status(experiment_id))

@router.get('/{experiment_id}/results')
def results(experiment_id:str): return found(get_experiment_results(experiment_id))

@router.get('/{experiment_id}/recommendation')
def recommendation(experiment_id:str):
    found(get_experiment_status(experiment_id)); return {'recommendation':get_recommendation(experiment_id)}

@router.get('/{experiment_id}/events',response_model=list[RequestEventResponse])
def events(experiment_id:str,offset:int=Query(0,ge=0),limit:int=Query(100,ge=1,le=1000)):
    with SessionLocal() as db:
        found(db.get(Experiment,experiment_id))
        return db.query(RequestEvent).filter_by(experiment_id=experiment_id).order_by(RequestEvent.timestamp,RequestEvent.id).offset(offset).limit(limit).all()
