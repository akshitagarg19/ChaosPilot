from threading import Lock
from fastapi import APIRouter, HTTPException, BackgroundTasks, Query
from backend.database import SessionLocal, Experiment, RequestEvent
from backend.schemas import ExperimentCreate, ExperimentResponse, RequestEventResponse
from backend.experimentation.experiment_engine import create_experiment, run_experiment, get_experiment_status, get_experiment_results, get_recommendation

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
    # Development-only approval; never authorizes real rollout.
    with lock, SessionLocal() as db:
        e=found(db.get(Experiment,experiment_id))
        if e.status!='draft' or e.configuration.get('assignment_source')!='local': raise HTTPException(409,'Not a local draft')
        e.flag_snapshot={'source':'local','allocation':[34,33,33]}; e.status='approved'; db.commit()
        return {'status':'approved','source':'local'}

@router.post('/{experiment_id}/run',status_code=202)
def run(experiment_id:str,tasks:BackgroundTasks):
    with lock, SessionLocal() as db:
        e=found(db.get(Experiment,experiment_id))
        if e.status!='approved' or not e.flag_snapshot: raise HTTPException(409,'Approved snapshot required')
        if e.configuration.get('assignment_source')!='local': raise HTTPException(409,'Flagsmith integration pending')
        if db.query(Experiment).filter(Experiment.status.in_(['queued','running'])).first(): raise HTTPException(409,'Another run active')
        e.status='queued'; db.commit()
    tasks.add_task(run_experiment,experiment_id)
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
