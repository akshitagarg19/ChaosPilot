import asyncio
import hashlib
import random
from dataclasses import dataclass


class DependencyError(Exception):
    pass


@dataclass(frozen=True)
class ScenarioConfig:
    name: str
    failure_probability: float
    min_delay_ms: int
    max_delay_ms: int
    description: str


SCENARIOS = {
    "healthy": ScenarioConfig(
        "healthy", 0.0, 10, 30,
        "Normal service operation"
    ),
    "degraded": ScenarioConfig(
        "degraded", 0.10, 100, 250,
        "Slow service with occasional failures"
    ),
    "intermittent": ScenarioConfig(
        "intermittent", 0.35, 30, 100,
        "Frequent intermittent failures"
    ),
    "outage": ScenarioConfig(
        "outage", 1.0, 10, 30,
        "Complete dependency outage"
    ),
    "recovery": ScenarioConfig(
        "recovery", 0.05, 20, 60,
        "Service recovering from disruption"
    )
}


class FailureSimulator:

    def __init__(self, scenario: str, seed: int = 42):
        if scenario not in SCENARIOS:
            raise ValueError(f"Unknown scenario: {scenario}")

        self.config = SCENARIOS[scenario]
        self.seed = seed

    def get_outcome(
        self,
        request_id: str,
        attempt: int = 0
    ):
        key = (
            f"{self.seed}:{self.config.name}:"
            f"{request_id}:{attempt}"
        )

        digest = hashlib.sha256(key.encode()).digest()

        rng = random.Random(
            int.from_bytes(digest[:8], "big")
        )

        delay_ms = rng.randint(
            self.config.min_delay_ms,
            self.config.max_delay_ms
        )

        failed = (
            rng.random()
            < self.config.failure_probability
        )

        return delay_ms, failed

    async def simulate(
        self,
        request_id: str,
        attempt: int = 0
    ):
        delay_ms, failed = self.get_outcome(
            request_id, attempt
        )

        await asyncio.sleep(delay_ms / 1000)

        if failed:
            raise DependencyError(
                f"Simulated {self.config.name} failure"
            )