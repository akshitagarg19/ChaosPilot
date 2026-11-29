from backend.database import SessionLocal, Experiment


def experiment_approved(experiment_id, proposal_id, allocations):
    with SessionLocal() as db:
        e = db.get(Experiment, experiment_id)
        if not e or e.status != "draft": raise RuntimeError("experiment not in draft")
        e.flag_snapshot = {"source": "flagsmith", "allocations": allocations, "proposal_id": proposal_id, "verified": True,
                           "allocation": [allocations[s] for s in ("standard_retry", "exponential_backoff", "circuit_breaker")]}
        e.status = "approved"; db.commit()
