"""Provider ordering and per-provider failure cooldown."""
from __future__ import annotations
import time
from dataclasses import dataclass
from typing import Callable, Iterable

@dataclass
class ProviderHealth:
    failures: int = 0
    cooldown_until: float = 0.0
    last_error: str | None = None

class ProviderManager:
    def __init__(self, providers: Iterable, cooldown_seconds: float = 300.0, clock: Callable[[], float] = time.monotonic):
        self.providers = list(providers)
        self.cooldown_seconds = cooldown_seconds
        self.clock = clock
        self.health = {provider.name: ProviderHealth() for provider in self.providers}

    def available(self):
        now = self.clock()
        return [p for p in self.providers if self.health[p.name].cooldown_until <= now]

    def mark_success(self, provider):
        state = self.health[provider.name]
        state.failures, state.cooldown_until, state.last_error = 0, 0.0, None

    def mark_failure(self, provider, error: Exception):
        state = self.health[provider.name]
        state.failures += 1
        state.cooldown_until = self.clock() + self.cooldown_seconds
        state.last_error = f"{type(error).__name__}: {error}"

    def status(self):
        now = self.clock()
        return {name: {
            "failures": state.failures,
            "cooling_down": state.cooldown_until > now,
            "cooldown_remaining_seconds": max(0.0, state.cooldown_until - now),
            "last_error": state.last_error,
        } for name, state in self.health.items()}
