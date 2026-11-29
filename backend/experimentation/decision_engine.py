from backend.experimentation.statistics import wilson

def recommend(metrics, source):
    control=metrics['standard_retry']
    comparisons={}
    eligible=[]
    for name,m in metrics.items():
        if name=='standard_retry': continue
        a=wilson(m['valid_successes'],m['n'],2.50)
        b=wilson(control['valid_successes'],control['n'],2.50)
        diff=m['success_rate']-control['success_rate'] if a and b else None
        lower=a[0]-b[1] if a and b else None
        passed=m['n']>=100 and control['n']>=100 and m['p95_ms']<=500 and m['invalid_fallbacks']==0 and lower>0
        comparisons[name]=dict(difference=diff, conservative_lower_bound=lower, guardrails_pass=bool(passed))
        if passed: eligible.append(name)
    winner=max(eligible,key=lambda x:metrics[x]['success_rate']) if eligible else None
    return dict(action='propose_rollout' if winner and source=='flagsmith' else 'continue_testing', candidate=winner, comparisons=comparisons, rationale='Requires real flag assignment, sufficient samples and positive conservative difference with latency and fallback guardrails.')
