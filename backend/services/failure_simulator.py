import asyncio, hashlib, random
from dataclasses import dataclass
class DependencyError(Exception): pass
@dataclass(frozen=True)
class ScenarioConfig:
    name:str
    failure_probability:float
    min_delay_ms:int
    max_delay_ms:int
    description:str
SCENARIOS={s.name:s for s in [ScenarioConfig('healthy',0,10,30,'Normal operation'),ScenarioConfig('degraded',.1,100,250,'Slow service'),ScenarioConfig('intermittent',.35,30,100,'Intermittent failures'),ScenarioConfig('outage',1,10,30,'Complete outage'),ScenarioConfig('recovery',.05,20,60,'Recovering service')]}
class FailureSimulator:
    def __init__(self,scenario,seed=42):
        self.config=SCENARIOS[scenario]; self.seed=seed
    def get_outcome(self,request_id,attempt=0):
        digest=hashlib.sha256(f'{self.seed}:{self.config.name}:{request_id}:{attempt}'.encode()).digest()
        rng=random.Random(int.from_bytes(digest[:8],'big'))
        return rng.randint(self.config.min_delay_ms,self.config.max_delay_ms),rng.random()<self.config.failure_probability
    async def simulate(self,request_id,attempt=0):
        delay,failed=self.get_outcome(request_id,attempt)
        await asyncio.sleep(delay/1000)
        if failed: raise DependencyError(f'Simulated {self.config.name} failure')
