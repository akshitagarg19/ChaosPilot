"""Backend-enforced approvals, idempotent execution, audit trail."""
import os, json, sqlite3, hashlib, uuid, time
from backend.flags import flag_manager as fm

STRATS = {"standard_retry", "exponential_backoff", "circuit_breaker"}
ACTIONS = {"experiment_config", "rollout", "rollback"}


class ApprovalError(Exception):
    pass


def _db():
    c = sqlite3.connect(os.getenv("APPROVAL_DB", "approvals.db"), isolation_level=None)
    c.row_factory = sqlite3.Row
    c.executescript("""
    CREATE TABLE IF NOT EXISTS approvals(id TEXT PRIMARY KEY, experiment_id TEXT, action TEXT,
      environment TEXT, before_cfg TEXT, before_hash TEXT, after_cfg TEXT, reason TEXT,
      evidence TEXT, status TEXT, proposer TEXT, approver TEXT, created_at REAL,
      expires_at REAL, decided_at REAL, outcome TEXT, ref_id TEXT);
    CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, actor TEXT,
      event TEXT, proposal_id TEXT, detail TEXT);""")
    return c


def chash(cfg): return hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()


def _alloc(cfg): return {k: int(v) for k, v in cfg["allocations"].items()}


def audit(actor, event, pid=None, detail=None):
    _db().execute("INSERT INTO audit(ts,actor,event,proposal_id,detail) VALUES(?,?,?,?,?)",
                  (time.time(), actor, event, pid, json.dumps(detail or {})))


def validate(cfg):
    a = cfg.get("allocations")
    if not isinstance(a, dict) or set(a) != STRATS: raise ApprovalError("allocations must cover exactly the 3 strategies")
    if any(not 0 <= int(v) <= 100 for v in a.values()) or sum(int(v) for v in a.values()) != 100:
        raise ApprovalError("allocations must be 0-100 and sum to 100")


def propose(experiment_id, action, after, reason, evidence, proposer, ref_id=None):
    if action not in ACTIONS: raise ApprovalError("unknown action")
    validate(after)
    before = fm.get_flag_configuration()
    pid = uuid.uuid4().hex[:12]
    now = time.time()
    _db().execute("INSERT INTO approvals VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (pid, experiment_id, action, os.getenv("FLAGSMITH_ENV_NAME", "test"), json.dumps(before),
         chash(before), json.dumps(after), reason, json.dumps(evidence or {}), "pending", proposer,
         None, now, now + int(os.getenv("APPROVAL_TTL", "1800")), None, None, ref_id))
    audit(proposer, "proposed", pid, {"action": action})
    return pid


def get(pid):
    r = _db().execute("SELECT * FROM approvals WHERE id=?", (pid,)).fetchone()
    if not r: raise ApprovalError("not found")
    return dict(r)


def list_approvals(status=None):
    q, a = "SELECT * FROM approvals", ()
    if status: q, a = q + " WHERE status=?", (status,)
    return [dict(r) for r in _db().execute(q + " ORDER BY created_at DESC", a)]


def list_audit(): return [dict(r) for r in _db().execute("SELECT * FROM audit ORDER BY id DESC")]


def reject(pid, reviewer):
    n = _db().execute("UPDATE approvals SET status='rejected',approver=?,decided_at=? WHERE id=? AND status='pending'",
                      (reviewer, time.time(), pid)).rowcount
    if not n: raise ApprovalError(f"cannot reject; state={get(pid)['status']}")
    audit(reviewer, "rejected", pid)


def approve_and_execute(pid, reviewer):
    db = _db()
    n = db.execute("UPDATE approvals SET status='approved',approver=?,decided_at=? WHERE id=? AND status='pending' AND expires_at>?",
                   (reviewer, time.time(), pid, time.time())).rowcount
    if not n:
        r = get(pid)
        if r["status"] == "pending": db.execute("UPDATE approvals SET status='expired' WHERE id=?", (pid,))
        raise ApprovalError(f"cannot approve; state={'expired' if r['status']=='pending' else r['status']}")
    audit(reviewer, "approved", pid)
    return execute(pid, reviewer)


def execute(pid, actor):
    db = _db()
    # idempotency: only one caller can move approved -> executing
    if not db.execute("UPDATE approvals SET status='executing' WHERE id=? AND status='approved'", (pid,)).rowcount:
        raise ApprovalError("already executed or not approved")
    r = get(pid)
    after = json.loads(r["after_cfg"])

    def fail(msg):
        db.execute("UPDATE approvals SET status='failed',outcome=? WHERE id=?", (msg, pid))
        audit(actor, "failed", pid, {"error": msg})
        return get(pid)
    try:
        if chash(fm.get_flag_configuration()) != r["before_hash"]:
            return fail("stale: live configuration changed since proposal")
        fm.apply_configuration(after)
        if _alloc(fm.get_flag_configuration()) != _alloc(after):
            return fail("readback mismatch after apply")
        if r["action"] == "experiment_config" and r["experiment_id"]:
            from backend.governance.hooks import experiment_approved
            experiment_approved(r["experiment_id"], pid, _alloc(after))
    except Exception as e:
        return fail(f"{type(e).__name__}: {e}")
    db.execute("UPDATE approvals SET status='executed',outcome='verified by readback' WHERE id=?", (pid,))
    audit(actor, "executed", pid)
    return get(pid)


def propose_rollback(executed_pid, reason, proposer):
    r = get(executed_pid)
    if r["status"] != "executed": raise ApprovalError("can only roll back an executed change")
    return propose(r["experiment_id"], "rollback", json.loads(r["before_cfg"]), reason, {}, proposer, ref_id=executed_pid)
