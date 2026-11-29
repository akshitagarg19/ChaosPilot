import asyncio
import inspect
from uuid import uuid4
from backend.database import SessionLocal, Experiment, Scenario, RequestEvent, utc_now
from backend.services.mock_service import MockCatalogueService, PRODUCTS
from backend.recovery import standard_retry, exponential_backoff
from backend.recovery.circuit_breaker import CircuitBreaker
from backend.experimentation.traffic_generator import workload, local_assignment, VARIANTS
from backend.experimentation.event_logger import record
from backend.experimentation.metrics import summarize
from backend.experimentation.decision_engine import recommend

async def run_experiment(experiment_id, assign=None):
    with SessionLocal() as db:
        e=db.get(Experiment,experiment_id)
        if not e or e.status!='queued': return
        e.status='running'; e.started_at=utc_now(); db.commit()
        try:
            config=e.configuration
            source=config.get('assignment_source','local')
            if source=='flagsmith' and assign is None: raise RuntimeError('Flagsmith adapter not connected')
            service=MockCatalogueService(e.scenario.name,e.seed)
            breaker=CircuitBreaker()
            # Explicit healthy warm-up, excluded from measured traffic.
            warm=MockCatalogueService('healthy',e.seed)
            for pid in PRODUCTS:
                breaker.cache.put(pid,await warm.get_product(pid,f'warm-{pid}'))
            for uid,pid in workload(e.seed,e.total_requests):
                variant=assign(uid) if source=='flagsmith' else local_assignment(uid)
                if inspect.isawaitable(variant): variant=await variant
                if variant not in VARIANTS: raise RuntimeError('Invalid flag assignment; run stopped')
                fn={'standard_retry':standard_retry.execute,'exponential_backoff':exponential_backoff.execute,'circuit_breaker':breaker.execute}[variant]
                outcome=await fn(service,pid,uid)
                record(db,e.id,uid,variant,e.scenario.name,outcome)
                e.completed_requests+=1; db.commit()
            e.status='completed'
        except Exception as exc:
            db.rollback(); e.status='failed'; e.error_message=type(exc).__name__
        finally:
            e.ended_at=utc_now(); db.commit()

def get_experiment_results(experiment_id):
    with SessionLocal() as db:
        e=db.get(Experiment,experiment_id)
        if not e: return None
        metrics=summarize(db.query(RequestEvent).filter_by(experiment_id=e.id).all())
        return dict(experiment_id=e.id,status=e.status,hypothesis=e.hypothesis,metrics=metrics,recommendation=recommend(metrics,e.configuration.get('assignment_source')) if e.status=='completed' else None)

def get_recommendation(experiment_id):
    r=get_experiment_results(experiment_id)
    return r['recommendation'] if r else None

def get_experiment_status(experiment_id):
    with SessionLocal() as db:
        e=db.get(Experiment,experiment_id)
        return dict(experiment_id=e.id,status=e.status,completed_requests=e.completed_requests,total_requests=e.total_requests,error_message=e.error_message) if e else None

def create_experiment(config):
    with SessionLocal() as db:
        scenario=db.get(Scenario,config['scenario_id'])
        if not scenario: raise ValueError('Unknown scenario')
        e=Experiment(id=str(uuid4()),name=config['name'],hypothesis=config['hypothesis'],scenario_id=scenario.id,seed=config.get('seed',42),total_requests=config.get('total_requests',3000),configuration={'assignment_source':config.get('assignment_source','local'),'scenario':scenario.name,'failure_probability':scenario.failure_probability,'min_delay_ms':scenario.min_delay_ms,'max_delay_ms':scenario.max_delay_ms},flag_snapshot={})
        db.add(e); db.commit(); return e.id
