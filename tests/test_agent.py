import json
from backend.agent import agent


def llm_script(steps):
    it = iter(steps)
    return lambda msgs: next(it)


def call(name, args): return {"role": "assistant", "content": None, "tool_calls": [{"id": "1", "function": {"name": name, "arguments": json.dumps(args)}}]}


def test_malformed_and_unknown_tool_do_not_crash():
    r = agent.chat([{"role": "user", "content": "go"}], llm=llm_script([call("hack", {}), {"role": "assistant", "content": "done"}]))
    assert r["tool_log"][0]["ok"] is False and r["reply"] == "done"


def test_run_refused_without_approval(monkeypatch, tmp_path):
    monkeypatch.setenv("APPROVAL_DB", str(tmp_path / "a.db"))
    r = agent.chat([{"role": "user", "content": "run"}], llm=llm_script([call("run_experiment", {"experiment_id": "e", "proposal_id": "nope"}), {"role": "assistant", "content": "x"}]))
    assert r["tool_log"][0]["ok"] is False


def test_loop_bounded():
    r = agent.chat([{"role": "user", "content": "x"}], llm=lambda m: call("hack", {}))
    assert "limit" in r["reply"]
