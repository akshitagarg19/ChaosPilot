from backend.experimentation.traffic_generator import workload, local_assignment, VARIANTS

def test_workload():
    a=workload(42,100); assert a==workload(42,100)
    assert len({u for u,p in a})==100
    assert all(local_assignment(u) in VARIANTS for u,p in a)
