import json
from fastapi.testclient import TestClient
from backend.main import app
from backend.flags import flag_manager as fm, flagsmith_client as fc
from backend.experimentation.traffic_generator import local_assignment

EQ = {"standard_retry": 34, "exponential_backoff": 33, "circuit_breaker": 33}


def test_full_flow(monkeypatch, tmp_path):
    monkeypatch.setenv("APPROVAL_DB", str(tmp_path / "a.db"))
    monkeypatch.setenv("REVIEWER_TOKENS", "alice:tok")
    st = {"allocations": dict(EQ)}
    monkeypatch.setattr(fm, "get_flag_configuration", lambda: {"enabled": True, "control_value": "standard_retry", "allocations": dict(st["allocations"])})
    monkeypatch.setattr(fm, "apply_configuration", lambda c: st.update(allocations=dict(c["allocations"])))
    monkeypatch.setattr(fc, "get_recovery_strategy", lambda uid: fc.Assignment(local_assignment(uid), "flagsmith"))
    H = {"X-Reviewer-Token": "tok"}
    with TestClient(app) as c:
        sid = next(s["id"] for s in c.get("/api/scenarios").json() if s["name"] == "intermittent")
        eid = c.post("/api/experiments", json=dict(name="flow test", hypothesis="Breaker improves valid success", scenario_id=sid, total_requests=30, seed=7, assignment_source="flagsmith")).json()["experiment_id"]
        assert c.post(f"/api/experiments/{eid}/run").status_code == 409          # no run without approval
        assert c.post(f"/api/experiments/{eid}/start").status_code == 401         # token required
        pid = c.post(f"/api/experiments/{eid}/propose-config", headers=H).json()["proposal_id"]
        assert c.post(f"/api/approvals/{pid}/approve", headers=H).json()["status"] == "executed"
        assert c.get(f"/api/experiments/{eid}").json()["status"] == "approved"
        assert c.post(f"/api/experiments/{eid}/start", headers=H).status_code == 202
        assert c.get(f"/api/experiments/{eid}/status").json()["status"] == "completed"
        assert c.get(f"/api/experiments/{eid}/results").json()["metrics"]
