from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel
from backend.governance import approval as ap
from backend.flags import flag_manager as fm
from backend.experimentation import runner
from .auth import reviewer

EQUAL = {'standard_retry': 34, 'exponential_backoff': 33, 'circuit_breaker': 33}

router = APIRouter(prefix="/api")


class Propose(BaseModel):
    experiment_id: str
    strategy: str | None = None      # rollout target
    reason: str = ""


class RollbackReq(BaseModel):
    proposal_id: str
    reason: str = ""


def _wrap(fn, *a):
    try: return fn(*a)
    except ap.ApprovalError as e: raise HTTPException(409, str(e))
    except fm.FlagError as e: raise HTTPException(502, str(e))


@router.get("/flags")
def flags(): return _wrap(fm.get_flag_configuration)


@router.get("/approvals")
def approvals(status: str | None = None): return ap.list_approvals(status)


@router.post("/approvals/{pid}/approve")
def approve(pid: str, who: str = Depends(reviewer)): return _wrap(ap.approve_and_execute, pid, who)


@router.post("/approvals/{pid}/reject")
def reject(pid: str, who: str = Depends(reviewer)): return _wrap(ap.reject, pid, who) or {"status": "rejected"}


@router.post("/rollout/propose")
def rollout(b: Propose, who: str = Depends(reviewer)):
    if b.strategy not in ap.STRATS: raise HTTPException(422, "unknown strategy")
    from backend.experimentation.experiment_engine import get_recommendation
    rec = get_recommendation(b.experiment_id)
    if not rec or rec.get("candidate") != b.strategy or not rec["comparisons"][b.strategy]["guardrails_pass"]:
        raise HTTPException(409, "Evidence does not support rolling out this strategy")
    after = {"allocations": {s: (100 if s == b.strategy else 0) for s in ap.STRATS}}
    return {"proposal_id": _wrap(ap.propose, b.experiment_id, "rollout", after, b.reason, rec, who)}


@router.post("/rollback/propose")
def rollback(b: RollbackReq, who: str = Depends(reviewer)):
    return {"proposal_id": _wrap(ap.propose_rollback, b.proposal_id, b.reason, who)}


@router.get("/audit")
def audit(who: str = Depends(reviewer)): return ap.list_audit()


def _draft(eid):
    from backend.database import SessionLocal, Experiment
    with SessionLocal() as db:
        e = db.get(Experiment, eid)
        if not e: raise HTTPException(404, "Experiment not found")
        if e.status != "draft" or e.configuration.get("assignment_source") != "flagsmith":
            raise HTTPException(409, "Only Flagsmith-sourced drafts can be proposed")
        return e.name


@router.post("/experiments/{eid}/propose-config")
def propose_config(eid: str, who: str = Depends(reviewer)):
    name = _draft(eid)
    return {"proposal_id": _wrap(ap.propose, eid, "experiment_config", {"allocations": EQUAL}, f"Start experiment: {name}", {}, who)}


@router.post("/experiments/{eid}/start", status_code=202)
def start(eid: str, tasks: BackgroundTasks, who: str = Depends(reviewer)):
    try: runner.queue(eid)
    except LookupError: raise HTTPException(404, "Experiment not found")
    except runner.RunError as e: raise HTTPException(409, str(e))
    ap.audit(who, "run_started", None, {"experiment_id": eid})
    tasks.add_task(runner.execute, eid)
    return {"experiment_id": eid, "status": "queued"}
