"""OpenAI-compatible tool-calling loop (works with OpenAI or Gemini's OpenAI-compatible endpoint)."""
import os, json, httpx
from .prompts import SYSTEM
from .tools import SCHEMAS, HANDLERS

MAX_STEPS = 6


def _llm(messages):
    base = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
    r = httpx.post(f"{base}/chat/completions", timeout=60,
                   headers={"Authorization": f"Bearer {os.environ['LLM_API_KEY']}"},
                   json={"model": os.environ["LLM_MODEL"], "messages": messages, "tools": SCHEMAS})
    r.raise_for_status()
    return r.json()["choices"][0]["message"]


def _trim(x, n=6000):
    s = json.dumps(x, default=str)
    return s if len(s) <= n else s[:n] + '..."truncated"'


def chat(history: list[dict], llm=_llm):
    msgs, log = [{"role": "system", "content": SYSTEM}] + history, []
    for _ in range(MAX_STEPS):
        try: m = llm(msgs)
        except Exception as e: return {"reply": f"LLM unavailable: {type(e).__name__}", "tool_log": log}
        msgs.append(m)
        calls = m.get("tool_calls")
        if not calls: return {"reply": m.get("content") or "", "tool_log": log}
        for c in calls:
            name = c["function"]["name"]
            try:
                args = json.loads(c["function"]["arguments"] or "{}")
                if name not in HANDLERS: raise ValueError("unknown tool")
                out = HANDLERS[name](**args)
                log.append({"tool": name, "args": args, "ok": "error" not in (out or {}) if isinstance(out, dict) else True})
            except Exception as e:
                out = {"error": f"{type(e).__name__}: {e}"}
                log.append({"tool": name, "ok": False, "error": out["error"]})
            msgs.append({"role": "tool", "tool_call_id": c["id"], "content": _trim(out)})
    return {"reply": "Stopped: tool-call limit reached.", "tool_log": log}
