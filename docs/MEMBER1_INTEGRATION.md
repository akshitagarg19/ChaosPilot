# Member 1 continuation
Extract into existing repository, not a new Git repository. Existing config, database, schemas, services and main remain intact. Add these lines at the end of backend/main.py:

```python
from backend.routes.experiment_routes import router as experiment_router
app.include_router(experiment_router)
```

Run `python -m pytest -v`, then `python -m scripts.simulate_traffic --count 90`. Run the CLI only when no server experiment is active. Local assignments are explicitly not Flagsmith. Member 2 must wire authenticated approval, actual assignment adapter and snapshot verification before enabling real runs. Single process only. Sequential pilot, static scenarios, cache warm-up excluded, unique synthetic users. Recovery time and time-varying schedule not implemented. No fabricated results. Review actual results and add README/demo after integration. Do not expose local approval route publicly. No credentials included.
