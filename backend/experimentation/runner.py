"""Queues and executes runs. Flagsmith runs need a verified, approved snapshot and an unchanged live flag."""
import asyncio, threading
from threading import Lock
from backend.database import SessionLocal, Experiment
from backend.experimentation.experiment_engine import run_experiment

_lock = Lock()


class RunError(Exception):
    pass


def _alloc(c): return {k: int(v) for k, v in c["allocations"].items()}


def queue(experiment_id, allow_flagsmith=True):
    with _lock, SessionLocal() as db:
        e = db.get(Experiment, experiment_id)
        if e is None: raise LookupError(experiment_id)
        if e.status != "approved" or not e.flag_snapshot: raise RunError("Approved snapshot required")
        if e.configuration.get("assignment_source", "local") == "flagsmith":
            if not allow_flagsmith: raise RunError("Use /start with a reviewer token for Flagsmith runs")
            snap = e.flag_snapshot
            if snap.get("source") != "flagsmith" or not snap.get("allocations"): raise RunError("Flagsmith-verified snapshot required")
            from backend.flags import flag_manager as fm
            try: live = fm.get_flag_configuration()
            except Exception as ex: raise RunError(f"Cannot verify live flag: {type(ex).__name__}")
            if _alloc(live) != snap["allocations"]: raise RunError("Live flag changed since approval")
        if db.query(Experiment).filter(Experiment.status.in_(["queued", "running"])).first(): raise RunError("Another run active")
        e.status = "queued"; db.commit()


async def _flag_assign(uid):
    from backend.flags.flagsmith_client import get_recovery_strategy
    return (await asyncio.to_thread(get_recovery_strategy, str(uid))).strategy  # None stops the run


async def execute(experiment_id):
    with SessionLocal() as db:
        e = db.get(Experiment, experiment_id)
        src = e.configuration.get("assignment_source", "local") if e else "local"
    await run_experiment(experiment_id, assign=_flag_assign if src == "flagsmith" else None)


def start_in_thread(experiment_id):
    threading.Thread(target=lambda: asyncio.run(execute(experiment_id)), daemon=True).start()
