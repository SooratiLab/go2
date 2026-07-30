"""Fail-safe aggregation policy for independent robot stop sources."""
from dataclasses import dataclass
import math
from typing import Dict, Iterable, Optional


@dataclass(frozen=True)
class SourceState:
    stop_requested: bool
    updated_at: float


@dataclass(frozen=True)
class ArbitrationDecision:
    stop_requested: bool
    reason: str
    active_sources: tuple[str, ...]
    stale_sources: tuple[str, ...]


class StopArbiter:
    """Logical OR across fresh sources, treating missing or stale as stop."""

    def __init__(self, source_names: Iterable[str], source_timeout: float):
        names = tuple(dict.fromkeys(source_names))
        if not names:
            raise ValueError("at least one stop source is required")
        if any(not name for name in names):
            raise ValueError("stop source names must be non-empty")
        if source_timeout <= 0 or not math.isfinite(source_timeout):
            raise ValueError("source_timeout must be positive and finite")

        self.source_names = names
        self.source_timeout = source_timeout
        self._states: Dict[str, Optional[SourceState]] = {
            name: None for name in names
        }

    def update(
        self, source_name: str, stop_requested: bool, timestamp: float
    ) -> None:
        if source_name not in self._states:
            raise KeyError("unknown stop source: %s" % source_name)
        self._validate_timestamp(timestamp)
        self._states[source_name] = SourceState(
            stop_requested=bool(stop_requested),
            updated_at=timestamp,
        )

    def evaluate(self, timestamp: float) -> ArbitrationDecision:
        self._validate_timestamp(timestamp)
        active = []
        stale = []

        for name, state in self._states.items():
            if (
                state is None
                or timestamp < state.updated_at
                or timestamp - state.updated_at > self.source_timeout
            ):
                stale.append(name)
            elif state.stop_requested:
                active.append(name)

        if active:
            reason = "active_stop_request"
        elif stale:
            reason = "missing_or_stale_source"
        else:
            reason = "all_sources_clear"

        return ArbitrationDecision(
            stop_requested=bool(active or stale),
            reason=reason,
            active_sources=tuple(active),
            stale_sources=tuple(stale),
        )

    @staticmethod
    def _validate_timestamp(timestamp: float) -> None:
        if not math.isfinite(timestamp):
            raise ValueError("timestamp must be finite")

