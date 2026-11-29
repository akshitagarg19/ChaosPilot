import { useEffect, useState, useCallback } from "react";
import { api, BASE, NAMES, COLORS } from "./api.js";
import Stage from "./Stage.jsx";

const TABS = ["Overview", "Lab", "Results", "Agent", "Approvals", "Audit"];

function useLoad(fn, deps = []) {
  const [s, set] = useState({ loading: true, data: null, error: null });
  const load = useCallback(() => {
    fn().then((data) => set({ loading: false, data, error: null })).catch((e) => set({ loading: false, data: null, error: e.message }));
  }, deps);
  useEffect(load, [load]);
  return [s, load];
}
const State = ({ s, empty, children }) => s.loading ? <p className="muted">Loading…</p> : s.error ? <p className="err">{s.error}</p> : empty ? <p className="muted">{empty}</p> : children;
const pct = (x) => (x * 100).toFixed(1) + "%";

function useCount(to, ms = 700) {
  const [v, set] = useState(0);
  useEffect(() => {
    if (to == null || window.matchMedia("(prefers-reduced-motion: reduce)").matches) { set(to ?? 0); return; }
    let raf; const t0 = performance.now();
    const f = (n) => { const k = Math.min(1, (n - t0) / ms); set(to * (1 - (1 - k) ** 3)); if (k < 1) raf = requestAnimationFrame(f); };
    raf = requestAnimationFrame(f); return () => cancelAnimationFrame(raf);
  }, [to]);
  return v;
}

function Overview({ go, setSel }) {
  const [flags] = useLoad(() => api("/api/flags"));
  const [pend] = useLoad(() => api("/api/approvals?status=pending"));
  const [exps] = useLoad(() => api("/api/experiments"));
  const done = exps.data?.filter((e) => e.status === "completed").sort((a, b) => (b.ended_at || "").localeCompare(a.ended_at || ""))[0];
  const [latest] = useLoad(() => done ? api(`/api/experiments/${done.id}/results`) : Promise.resolve(null), [done?.id]);
  const best = latest.data?.metrics && Object.entries(latest.data.metrics).sort((a, b) => b[1].success_rate - a[1].success_rate)[0];
  const n = useCount(pend.data?.length ?? 0, 400);
  return <>
    <section className="hero">
      <Stage />
      <div className="heroText">
        <h1>Which recovery strategy keeps your app standing?</h1>
        <p>Send the same failing dependency through three strategies. Flagsmith splits the traffic, the data picks a winner, and a person signs off before anything ships.</p>
        <div className="row"><button className="primary" onClick={() => go("Lab")}>Start an experiment</button><button className="ghost" onClick={() => go("Agent")}>Ask the agent</button></div>
      </div>
      <ul className="legend">{Object.keys(NAMES).map((k) => <li key={k}><i style={{ background: COLORS[k] }} />{NAMES[k]}</li>)}<li><i style={{ background: "#ff5a4e" }} />Failed request</li></ul>
    </section>
    <section className="trio">
      <div><h2>Traffic split in Flagsmith</h2>
        <State s={flags}>
          {Object.entries(flags.data?.allocations || {}).map(([k, v]) => <div key={k} className="split"><span>{NAMES[k] || k}</span><div className="bar"><div className="fill" style={{ width: v + "%", background: COLORS[k] }} /></div><b>{v}%</b></div>)}
        </State></div>
      <div><h2>Waiting for a person</h2>
        <State s={pend}><p className="big">{Math.round(n)}</p><p className="muted">{pend.data?.length ? "proposals need a decision." : "Nothing pending."}</p>
          {!!pend.data?.length && <button className="ghost" onClick={() => go("Approvals")}>Review them</button>}</State></div>
      <div><h2>Latest finished run</h2>
        {!done ? <p className="muted">No completed experiment yet.</p> : <State s={latest}>{best && <>
          <p className="big" style={{ color: COLORS[best[0]] }}>{pct(best[1].success_rate)}</p>
          <p className="muted">valid success with {NAMES[best[0]].toLowerCase()} across {best[1].n} requests.</p>
          <button className="ghost" onClick={() => { setSel(done.id); go("Results"); }}>Open results</button></>}</State>}</div>
    </section>
  </>;
}

function Lab({ token, go, setSel }) {
  const [sc] = useLoad(() => api("/api/scenarios"));
  const [ex, load] = useLoad(() => api("/api/experiments"));
  const [f, setF] = useState({ name: "", hypothesis: "", scenario_id: "", total_requests: 300, seed: 42 });
  const [msg, setMsg] = useState(null);
  useEffect(() => {
    if (!ex.data?.some((e) => ["queued", "running"].includes(e.status))) return;
    const t = setInterval(load, 2000); return () => clearInterval(t);
  }, [ex.data]);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  async function run(fn) { setMsg(null); try { await fn(); } catch (e) { setMsg(e.message); } load(); }
  const create = () => run(() => api("/api/experiments", { method: "POST", body: { ...f, scenario_id: +f.scenario_id, total_requests: +f.total_requests, seed: +f.seed, assignment_source: "flagsmith" } }).then(() => setF({ ...f, name: "", hypothesis: "" })));
  const act = (e) => {
    const p = `/api/experiments/${e.id}`;
    if (e.status === "draft") return <button className="ghost" onClick={() => run(async () => { await api(p + "/propose-config", { method: "POST", token }); go("Approvals"); })}>Ask for approval</button>;
    if (e.status === "approved") return <button className="primary" onClick={() => run(() => api(p + "/start", { method: "POST", token }))}>Start run</button>;
    if (["queued", "running"].includes(e.status)) return <div className="bar thin"><div className="fill live" style={{ width: (e.completed_requests / e.total_requests) * 100 + "%", background: "#ffb020" }} /></div>;
    if (e.status === "completed") return <button className="ghost" onClick={() => { setSel(e.id); go("Results"); }}>See results</button>;
    return <span className="err">{e.error_message || e.status}</span>;
  };
  return <>
    <h2>New experiment</h2>
    <div className="form">
      <label>Name<input value={f.name} onChange={set("name")} /></label>
      <label className="wide">Hypothesis<input value={f.hypothesis} onChange={set("hypothesis")} placeholder="Circuit breaker keeps more requests valid under intermittent failures" /></label>
      <label>Failure scenario<select value={f.scenario_id} onChange={set("scenario_id")}><option value="">Choose…</option>{sc.data?.map((s) => <option key={s.id} value={s.id}>{s.name} ({Math.round(s.failure_probability * 100)}% fail)</option>)}</select></label>
      <label>Requests<input type="number" min="30" max="1000" value={f.total_requests} onChange={set("total_requests")} /></label>
      <label>Seed<input type="number" value={f.seed} onChange={set("seed")} /></label>
      <button className="primary" disabled={!f.name || f.hypothesis.length < 10 || !f.scenario_id} onClick={create}>Create draft</button>
    </div>
    {msg && <p className="err">{msg}</p>}
    <h2>Experiments</h2>
    <State s={ex} empty={!ex.data?.length && "No experiments yet. Create a draft above."}>
      <ul className="list">{[...ex.data].reverse().map((e) => <li key={e.id}><div><b>{e.name}</b><span className={"tag " + e.status}>{e.status}</span><small>{e.completed_requests}/{e.total_requests} requests</small></div>{act(e)}</li>)}</ul>
    </State>
  </>;
}

function Results({ sel, setSel, token, go }) {
  const [list] = useLoad(() => api("/api/experiments"));
  const [res] = useLoad(() => sel ? api(`/api/experiments/${sel}/results`) : Promise.resolve(null), [sel]);
  const [shown, setShown] = useState(false); const [msg, setMsg] = useState(null);
  useEffect(() => { setShown(false); const r = requestAnimationFrame(() => setShown(true)); return () => cancelAnimationFrame(r); }, [res.data]);
  const m = res.data?.metrics ? Object.entries(res.data.metrics) : [], rec = res.data?.recommendation;
  async function rollout() {
    setMsg(null);
    try { await api("/api/rollout/propose", { method: "POST", token, body: { experiment_id: sel, strategy: rec.candidate, reason: rec.rationale } }); go("Approvals"); } catch (e) { setMsg(e.message); }
  }
  return <>
    <State s={list}><select value={sel} onChange={(e) => setSel(e.target.value)}><option value="">Choose an experiment…</option>
      {list.data?.filter((e) => e.status === "completed").map((e) => <option key={e.id} value={e.id}>{e.name}</option>)}</select></State>
    {sel && <State s={res} empty={!m.length && "No events recorded for this experiment."}>
      <p className="hyp">{res.data.hypothesis}</p>
      <h2>Valid success rate</h2>
      {m.map(([k, v]) => <div key={k} className="rate"><span>{NAMES[k]}</span>
        <div className="bar tall"><div className="fill" style={{ width: shown ? v.success_rate * 100 + "%" : 0, background: COLORS[k] }} />
          <div className="ci" style={{ left: v.ci95[0] * 100 + "%", width: (v.ci95[1] - v.ci95[0]) * 100 + "%" }} /></div><b>{pct(v.success_rate)}</b></div>)}
      <small className="muted">Dark whisker is the 95% confidence interval.</small>
      <div className="scroll"><table><thead><tr><th>Strategy</th><th>Requests</th><th>P50 ms</th><th>P95 ms</th><th>P99 ms</th><th>Retries</th><th>Guardrails</th></tr></thead>
        <tbody>{m.map(([k, v]) => <tr key={k}><td>{NAMES[k]}</td><td>{v.n}</td><td>{v.p50_ms.toFixed(0)}</td><td>{v.p95_ms.toFixed(0)}</td><td>{v.p99_ms.toFixed(0)}</td><td>{v.mean_retries.toFixed(2)}</td>
          <td>{k === "standard_retry" ? "control" : rec?.comparisons?.[k] ? <span className={"tag " + (rec.comparisons[k].guardrails_pass ? "completed" : "failed")}>{rec.comparisons[k].guardrails_pass ? "pass" : "fail"}</span> : "n/a"}</td></tr>)}</tbody></table></div>
      {rec && <div className="verdict"><b>{rec.candidate ? `Evidence supports ${NAMES[rec.candidate]}.` : "Keep testing: no strategy cleared every guardrail."}</b><p>{rec.rationale}</p>
        {rec.candidate && rec.action === "propose_rollout" && <button className="primary" onClick={rollout}>Propose rollout</button>}
        {msg && <p className="err">{msg}</p>}</div>}
      <a href={`${BASE}/api/experiments/${sel}/events?limit=1000`} target="_blank" rel="noreferrer">Raw events (JSON)</a>
    </State>}
  </>;
}

function Agent() {
  const [msgs, setMsgs] = useState([]); const [text, setText] = useState(""); const [busy, setBusy] = useState(false); const [err, setErr] = useState(null);
  async function send() {
    const next = [...msgs, { role: "user", content: text }]; setMsgs(next); setText(""); setBusy(true); setErr(null);
    try { const r = await api("/api/agent/chat", { method: "POST", body: { messages: next.map(({ role, content }) => ({ role, content })) } }); setMsgs([...next, { role: "assistant", content: r.reply, tools: r.tool_log }]); }
    catch (e) { setErr(e.message); } finally { setBusy(false); }
  }
  return <>
    {!msgs.length && <p className="muted">Describe a reliability problem, like “checkout calls fail when the catalogue is slow”. The agent plans the experiment and asks you before touching any flag.</p>}
    {msgs.map((m, i) => <div key={i} className={"msg " + m.role}><p>{m.content}</p><div className="tools">{m.tools?.map((t, j) => <span key={j} className={t.ok ? "tag completed" : "tag failed"}>{t.tool}</span>)}</div></div>)}
    {busy && <p className="muted">Working…</p>}{err && <p className="err">{err}</p>}
    <textarea value={text} onChange={(e) => setText(e.target.value)} placeholder="What should we test?" />
    <button className="primary" disabled={busy || !text.trim()} onClick={send}>Send</button>
  </>;
}

function Approvals({ token }) {
  const [s, load] = useLoad(() => api("/api/approvals")); const [msg, setMsg] = useState(null);
  async function act(id, what) { setMsg(null); try { await api(`/api/approvals/${id}/${what}`, { method: "POST", token }); } catch (e) { setMsg(e.message); } load(); }
  return <State s={s} empty={!s.data?.length && "No proposals yet."}>
    {!token && <p className="muted">Enter a reviewer token in the sidebar to approve or reject.</p>}{msg && <p className="err">{msg}</p>}
    {s.data?.map((a) => { const b = JSON.parse(a.before_cfg).allocations, c = JSON.parse(a.after_cfg).allocations;
      return <article className="approval" key={a.id}>
        <header><b>{a.action.replace("_", " ")}</b><span className={"tag " + a.status}>{a.status}</span><small>{a.id}</small></header>
        <p>{a.reason}</p>
        <table><tbody>{Object.keys(c).map((k) => <tr key={k}><td>{NAMES[k]}</td><td>{b[k]}%</td><td className={b[k] !== c[k] ? "chg" : ""}>{c[k]}%</td></tr>)}</tbody></table>
        {a.outcome && <small className="muted">{a.outcome}</small>}
        {a.status === "pending" && <div className="row"><button className="primary" onClick={() => act(a.id, "approve")}>Approve and apply</button><button className="ghost" onClick={() => act(a.id, "reject")}>Reject</button></div>}
      </article>; })}
  </State>;
}

function Audit({ token }) {
  const [s] = useLoad(() => token ? api("/api/audit", { token }) : Promise.reject(new Error("Enter a reviewer token in the sidebar to see the audit trail.")), [token]);
  return <State s={s} empty={!s.data?.length && "No changes recorded yet."}><div className="scroll"><table><thead><tr><th>When</th><th>Who</th><th>What</th><th>Proposal</th></tr></thead>
    <tbody>{s.data?.map((r) => <tr key={r.id}><td>{new Date(r.ts * 1000).toLocaleString()}</td><td>{r.actor}</td><td>{r.event.replace("_", " ")}</td><td>{r.proposal_id}</td></tr>)}</tbody></table></div></State>;
}

export default function App() {
  const [tab, setTab] = useState("Overview"); const [sel, setSel] = useState("");
  const [token, setTok] = useState(() => { try { return sessionStorage.getItem("rt") || ""; } catch { return ""; } });
  const setToken = (v) => { setTok(v); try { sessionStorage.setItem("rt", v); } catch {} };
  const P = { Overview, Lab, Results, Agent, Approvals, Audit }[tab];
  return <div className="shell">
    <aside><div className="brand">ChaosPilot</div>
      <nav>{TABS.map((t) => <button key={t} className={t === tab ? "on" : ""} onClick={() => setTab(t)}>{t}</button>)}</nav>
      <label className="tok">Reviewer token<input type="password" value={token} onChange={(e) => setToken(e.target.value)} /></label></aside>
    <main key={tab}><P go={setTab} sel={sel} setSel={setSel} token={token} /></main>
  </div>;
}
