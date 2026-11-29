from uuid import uuid4
from backend.database import RequestEvent

def record(db, experiment_id, user_id, variant, scenario, outcome):
    db.add(RequestEvent(id=str(uuid4()), experiment_id=experiment_id, user_id=user_id, variant=variant, scenario=scenario, **outcome))
