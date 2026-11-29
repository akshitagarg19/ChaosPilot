# ChaosPilot
Python 3.11+; install `python -m pip install -r requirements.txt`.
Run `python -m pytest -v`, then `python -m uvicorn backend.main:app --reload`.
Swagger: http://127.0.0.1:8000/docs
Pilot: `python -m scripts.simulate_traffic --count 90`.
Flag assignment comes from Flagsmith; every flag change needs a reviewer approval enforced by the backend. See docs/DEPLOY.md. Limitations: sequential workload, static scenarios, single process, recovery time not measured.
