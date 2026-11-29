# ChaosPilot — Member 1 local MVP
Python 3.11+; install `python -m pip install -r requirements.txt`.
Run `python -m pytest -v`, then `python -m uvicorn backend.main:app --reload`.
Swagger: http://127.0.0.1:8000/docs
Pilot: `python -m scripts.simulate_traffic --count 90`.
Local synthetic assignments only; no production flag changes. Member 2 integration, final report and demo pending. Sequential workload and static scenarios are MVP limitations.
