"""Agent tools. Mutations only CREATE proposals; execution requires human approval."""
from backend.flags import flag_manager as fm
from backend.governance import approval as ap
from backend.experimentation import runner
from .integration import m1

EQUAL = {"standard_retry": 34, "exponential_backoff": 33, "circuit_breaker": 33}


def inspect_flags(): return fm.get_flag_configuration()


def list_scenarios():
    from backend.database import SessionLocal, Scenario
    with SessionLocal() as db:
        return [{"id": s.id, "name": s.name, "failure_probability": s.failure_probability} for s in db.query(Scenario).all()]


def create_experiment_plan(hypothesis, scenario, requests=300, seed=42):
    sc = {s["name"]: s["id"] for s in list_scenarios()}
    if scenario not in sc: return {"error": f"unknown scenario; choose one of {sorted(sc)}"}
    if not 30 <= int(requests) <= 1000: return {"error": "requests must be 30-1000 for a pilot"}
    eid = m1().create_experiment(dict(name=hypothesis[:60], hypothesis=hypothesis, scenario_id=sc[scenario],
                                      total_requests=int(requests), seed=int(seed), assignment_source="flagsmith"))
    return {"experiment_id": eid, "status": "draft"}


def propose_flag_change(experiment_id, reason):
    return {"proposal_id": ap.propose(experiment_id, "experiment_config", {"allocations": EQUAL}, reason, {}, "agent"),
            "status": "pending_human_approval"}


def run_experiment(experiment_id, proposal_id):
    p = ap.get(proposal_id)
    if p["status"] != "executed" or p["experiment_id"] != experiment_id:
        return {"error": "refused: no executed, approved configuration for this experiment"}
    try: runner.queue(experiment_id)
    except runner.RunError as e: return {"error": str(e)}
    runner.start_in_thread(experiment_id)
    return {"experiment_id": experiment_id, "status": "queued"}


def get_experiment_results(experiment_id): return m1().get_experiment_results(experiment_id)


def analyse_results(experiment_id):
    return {"results": m1().get_experiment_results(experiment_id)}   # engine output only; agent explains


def propose_rollout(experiment_id, strategy, reason):
    rec = m1().get_recommendation(experiment_id)
    if not rec or rec.get("candidate") != strategy or not rec["comparisons"][strategy]["guardrails_pass"]:
        return {"error": "refused: recommendation/guardrails do not support this rollout"}
    after = {"allocations": {s: (100 if s == strategy else 0) for s in ap.STRATS}}
    return {"proposal_id": ap.propose(experiment_id, "rollout", after, reason, rec, "agent"), "status": "pending_human_approval"}


def propose_rollback(proposal_id, reason):
    return {"proposal_id": ap.propose_rollback(proposal_id, reason, "agent"), "status": "pending_human_approval"}


def _s(name, desc, props, req):
    return {"type": "function", "function": {"name": name, "description": desc,
            "parameters": {"type": "object", "properties": props, "required": req}}}


S, I = {"type": "string"}, {"type": "integer"}
SCHEMAS = [
    _s("inspect_flags", "Read current recovery_strategy flag configuration.", {}, []),
    _s("list_scenarios", "List failure scenarios.", {}, []),
    _s("create_experiment_plan", "Create a DRAFT experiment (scenario by name).", {"hypothesis": S, "scenario": S, "requests": I, "seed": I}, ["hypothesis", "scenario"]),
    _s("propose_flag_change", "Propose the equal-split experiment config (needs human approval).", {"experiment_id": S, "reason": S}, ["experiment_id", "reason"]),
    _s("run_experiment", "Run after its config proposal was approved and executed.", {"experiment_id": S, "proposal_id": S}, ["experiment_id", "proposal_id"]),
    _s("get_experiment_results", "Fetch computed metrics.", {"experiment_id": S}, ["experiment_id"]),
    _s("analyse_results", "Get results and the deterministic recommendation.", {"experiment_id": S}, ["experiment_id"]),
    _s("propose_rollout", "Propose rollout of a supported strategy (needs approval).", {"experiment_id": S, "strategy": S, "reason": S}, ["experiment_id", "strategy", "reason"]),
    _s("propose_rollback", "Propose rollback of an executed change (needs approval).", {"proposal_id": S, "reason": S}, ["proposal_id", "reason"]),
]
HANDLERS = {f.__name__: f for f in [inspect_flags, list_scenarios, create_experiment_plan, propose_flag_change, run_experiment,
            get_experiment_results, analyse_results, propose_rollout, propose_rollback]}
