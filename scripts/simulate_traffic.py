import argparse, asyncio, json
from pathlib import Path
from backend.database import init_db, seed_scenarios, SessionLocal, Scenario, Experiment, RequestEvent
from backend.experimentation.experiment_engine import create_experiment, run_experiment, get_experiment_results
from backend.schemas import RequestEventResponse

async def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--count',type=int,default=90); parser.add_argument('--seed',type=int,default=42); args=parser.parse_args()
    if not 30<=args.count<=10000: parser.error('count must be 30..10000')
    init_db(); seed_scenarios()
    with SessionLocal() as db:
        sid=db.query(Scenario).filter_by(name='intermittent').one().id
    eid=create_experiment(dict(name='Local pilot',hypothesis='Circuit breaker improves valid success',scenario_id=sid,total_requests=args.count,seed=args.seed))
    with SessionLocal() as db:
        e=db.get(Experiment,eid); e.flag_snapshot={'source':'local','allocation':[34,33,33]}; e.status='queued'; db.commit()
    await run_experiment(eid)
    out=Path('results'); out.mkdir(exist_ok=True)
    result=get_experiment_results(eid)
    (out/f'{eid}-summary.json').write_text(json.dumps(result,indent=2))
    with SessionLocal() as db:
        rows=db.query(RequestEvent).filter_by(experiment_id=eid).all()
        (out/f'{eid}-events.json').write_text(json.dumps([RequestEventResponse.model_validate(r).model_dump(mode='json') for r in rows],indent=2))
    print(json.dumps(result,indent=2))

if __name__=='__main__': asyncio.run(main())
