from backend.experimentation.statistics import wilson
from backend.experimentation.metrics import summarize
from backend.experimentation.decision_engine import recommend

def test_empty():
    m=summarize([]); assert m['standard_retry']['success_rate'] is None
    assert recommend(m,'local')['action']=='continue_testing'

def test_interval():
    lo,hi=wilson(50,100); assert lo<.5<hi
