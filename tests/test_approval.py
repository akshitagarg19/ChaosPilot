import json, pytest
from backend.governance import approval as ap
from backend.flags import flag_manager as fm

EQ = {"standard_retry": 34, "exponential_backoff": 33, "circuit_breaker": 33}
CB = {"standard_retry": 0, "exponential_backoff": 0, "circuit_breaker": 100}


@pytest.fixture
def flag(monkeypatch, tmp_path):
    monkeypatch.setenv("APPROVAL_DB", str(tmp_path / "a.db"))
    st = {"cfg": {"enabled": True, "control_value": "standard_retry", "allocations": dict(EQ)}, "applied": 0}
    monkeypatch.setattr(fm, "get_flag_configuration", lambda: json.loads(json.dumps(st["cfg"])))
    def apply(c): st["applied"] += 1; st["cfg"]["allocations"] = dict(c["allocations"])
    monkeypatch.setattr(fm, "apply_configuration", apply)
    return st


def test_rollout_and_rollback(flag):
    pid = ap.propose("e1", "rollout", {"allocations": CB}, "ok", {}, "agent")
    assert ap.approve_and_execute(pid, "alice")["status"] == "executed"
    assert flag["cfg"]["allocations"] == CB
    rb = ap.propose_rollback(pid, "undo", "agent")
    assert ap.approve_and_execute(rb, "alice")["status"] == "executed"
    assert flag["cfg"]["allocations"] == EQ


def test_duplicate_execution_blocked(flag):
    pid = ap.propose("e1", "rollout", {"allocations": CB}, "", {}, "agent")
    ap.approve_and_execute(pid, "alice")
    with pytest.raises(ap.ApprovalError): ap.execute(pid, "alice")
    with pytest.raises(ap.ApprovalError): ap.approve_and_execute(pid, "alice")
    assert flag["applied"] == 1


def test_stale_rejected(flag):
    pid = ap.propose("e1", "rollout", {"allocations": CB}, "", {}, "agent")
    flag["cfg"]["allocations"] = {"standard_retry": 50, "exponential_backoff": 25, "circuit_breaker": 25}
    assert ap.approve_and_execute(pid, "alice")["status"] == "failed"
    assert flag["applied"] == 0


def test_reject_and_expiry(flag, monkeypatch):
    pid = ap.propose("e1", "rollout", {"allocations": CB}, "", {}, "agent")
    ap.reject(pid, "alice")
    with pytest.raises(ap.ApprovalError): ap.approve_and_execute(pid, "alice")
    monkeypatch.setenv("APPROVAL_TTL", "-1")
    p2 = ap.propose("e1", "rollout", {"allocations": CB}, "", {}, "agent")
    with pytest.raises(ap.ApprovalError): ap.approve_and_execute(p2, "alice")


def test_invalid_allocations(flag):
    with pytest.raises(ap.ApprovalError): ap.propose("e", "rollout", {"allocations": {**CB, "circuit_breaker": 90}}, "", {}, "a")


def test_unauthorised_http(flag, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend.routes.approval_routes import router
    monkeypatch.setenv("REVIEWER_TOKENS", "alice:secret")
    app = FastAPI(); app.include_router(router); c = TestClient(app)
    assert c.post("/api/approvals/x/approve").status_code == 401
    assert c.get("/api/audit", headers={"X-Reviewer-Token": "secret"}).status_code == 200
