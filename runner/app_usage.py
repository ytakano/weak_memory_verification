"""Normalize Codex App Server usage notifications for one fresh thread.

The generated CLI 0.174.0 schemas describe cumulative token usage and turn
status. They supply no final-usage marker, notification ordering guarantee,
or evidence that every provider request is reflected in the counters. A caller
may certify final usage only after establishing coverage through the run's
last turn, including usage incurred while an interruption was in flight.

Register turn IDs from the corresponding turn/start responses. Preserve the
raw stream separately and buffer notifications that arrive before registration.
Dispatch decoded JSON-RPC notifications in arrival order. The monitor performs
no I/O and leaves each message untouched.
"""

from collections.abc import Mapping
from dataclasses import asdict, dataclass, fields


USAGE_UPDATED = "thread/tokenUsage/updated"
TURN_COMPLETED = "turn/completed"
TERMINAL_STATUSES = ("completed", "interrupted", "failed")


def _counter(value):
    return value if type(value) is int and value >= 0 else None


@dataclass(frozen=True)
class TokenCounts:
    input_tokens_total: int
    input_tokens_cached: int | None
    output_tokens_total: int
    reasoning_tokens_reported: int | None

    @property
    def total_tokens(self):
        return self.input_tokens_total + self.output_tokens_total

    @classmethod
    def from_cumulative(cls, cumulative):
        if not isinstance(cumulative, Mapping):
            return None
        input_tokens = _counter(cumulative.get("inputTokens"))
        output_tokens = _counter(cumulative.get("outputTokens"))
        if input_tokens is None or output_tokens is None:
            return None
        if "totalTokens" in cumulative and _counter(cumulative["totalTokens"]) != input_tokens + output_tokens:
            return None
        cached = _counter(cumulative.get("cachedInputTokens"))
        reasoning = _counter(cumulative.get("reasoningOutputTokens"))
        return cls(
            input_tokens,
            cached if cached is not None and cached <= input_tokens else None,
            output_tokens,
            reasoning if reasoning is not None and reasoning <= output_tokens else None,
        )


class UsageMonitor:
    """Observe cumulative thread counters across sequential, registered turns."""

    def __init__(self, thread_id: str, token_limit: int | None = None):
        if not isinstance(thread_id, str) or not thread_id:
            raise ValueError("thread ID must be a nonempty string")
        if token_limit is not None and (type(token_limit) is not int or token_limit <= 0):
            raise ValueError("token limit must be a positive integer or None")
        self.thread_id = thread_id
        self.token_limit = token_limit
        self._turn_statuses: dict[str, str | None] = {}
        self._last_turn_id: str | None = None
        self._last_turn_terminal_tokens: int | None = None
        self._latest: TokenCounts | None = None
        self._latest_turn_id: str | None = None
        self._latest_update_delta: int | None = None
        self._unresolved_usage = False
        self._stop_requested = False
        self._stop_request_tokens: int | None = None

    def start_turn(self, turn_id: str):
        if not isinstance(turn_id, str) or not turn_id:
            raise ValueError("turn ID must be a nonempty string")
        if turn_id in self._turn_statuses:
            return
        if self._last_turn_id is not None and self._turn_statuses[self._last_turn_id] is None:
            raise ValueError("previous registered turn has no terminal notification")
        self._turn_statuses[turn_id] = None
        self._last_turn_id = turn_id
        self._last_turn_terminal_tokens = None

    @property
    def observed_tokens(self):
        return self._latest.total_tokens if self._latest is not None else None

    @property
    def limit_reached(self):
        observed = self.observed_tokens
        return self.token_limit is not None and observed is not None and observed >= self.token_limit

    def mark_stop_requested(self):
        """Capture the live usage when the caller first requests a stop."""
        if not self._stop_requested:
            self._stop_requested = True
            self._stop_request_tokens = self.observed_tokens

    def observe(self, message: Mapping):
        """Update the monitor from a decoded JSON-RPC notification."""
        method = message.get("method")
        params = message.get("params")
        if method not in (USAGE_UPDATED, TURN_COMPLETED) or not isinstance(params, Mapping):
            return "ignored"
        if params.get("threadId") != self.thread_id:
            return "ignored"
        if method == TURN_COMPLETED:
            turn = params.get("turn")
            if not isinstance(turn, Mapping):
                return "invalid"
            return self._observe_terminal(turn.get("id"), turn.get("status"))

        turn_id = params.get("turnId")
        if not isinstance(turn_id, str) or not turn_id:
            self._unresolved_usage = True
            return "invalid"
        if turn_id not in self._turn_statuses:
            return "ignored"
        usage = params.get("tokenUsage")
        counts = TokenCounts.from_cumulative(usage.get("total") if isinstance(usage, Mapping) else None)
        return self._observe_usage(turn_id, counts)

    def _observe_terminal(self, turn_id, status):
        if not isinstance(turn_id, str) or turn_id not in self._turn_statuses:
            return "ignored"
        if status not in TERMINAL_STATUSES:
            return "invalid"
        prior = self._turn_statuses[turn_id]
        if prior is not None:
            return "duplicate" if prior == status else "invalid"
        self._turn_statuses[turn_id] = status
        if turn_id == self._last_turn_id:
            self._last_turn_terminal_tokens = self.observed_tokens
        return "terminal"

    def _observe_usage(self, turn_id, counts):
        if counts is None:
            self._unresolved_usage = True
            return "invalid"
        previous = self._latest
        if previous is not None:
            input_delta = counts.input_tokens_total - previous.input_tokens_total
            output_delta = counts.output_tokens_total - previous.output_tokens_total
            if input_delta < 0 or output_delta < 0:
                if input_delta <= 0 and output_delta <= 0:
                    return "stale"
                self._unresolved_usage = True
                return "invalid"
            if input_delta == output_delta == 0 and turn_id != self._last_turn_id:
                return "stale"
            if counts == previous and turn_id == self._latest_turn_id and not self._unresolved_usage:
                return "duplicate"
            self._latest_update_delta = input_delta + output_delta
        self._latest = counts
        self._latest_turn_id = turn_id
        self._unresolved_usage = False
        return "usage"

    def report(self, *, final_usage_evidence: str | None = None):
        """Return plan §15.2 usage fields and monitoring observations.

        Pass a nonempty reference to independent evidence only after collection
        has established that the latest cumulative snapshot covers the whole
        run. A matched terminal event and usable usage from the last turn are
        also required. The same call without evidence returns a live snapshot.
        """
        status = self._turn_statuses.get(self._last_turn_id)
        observed = self.observed_tokens
        complete = (
            bool(final_usage_evidence and final_usage_evidence.strip())
            and status is not None
            and self._latest_turn_id == self._last_turn_id
            and self._latest is not None
            and not self._unresolved_usage
        )
        total = observed if complete else None
        final_counts = {
            field.name: getattr(self._latest, field.name) if complete else None
            for field in fields(TokenCounts)
        }
        partial = {**asdict(self._latest), "total_tokens": observed} if observed is not None and not complete else None
        boundary = self._stop_request_tokens if self._stop_requested else self._last_turn_terminal_tokens
        observed_overrun = max(0, observed - self.token_limit) if observed is not None and self.token_limit else None
        return {
            **final_counts,
            "thread_id": self.thread_id,
            "turn_id": self._last_turn_id,
            "turn_status": status,
            "last_usage_turn_id": self._latest_turn_id,
            "total_tokens": total,
            "token_limit": self.token_limit,
            "last_observed_tokens": observed if not complete else None,
            "last_observed_usage": partial,
            "latest_update_delta_tokens": self._latest_update_delta,
            "limit_reached": self.limit_reached,
            "tokens_at_stop_request": self._stop_request_tokens,
            "tokens_at_turn_completion": self._last_turn_terminal_tokens,
            "finalization_delta_tokens": total - boundary if total is not None and boundary is not None else None,
            "observed_finalization_delta_tokens": observed - boundary if observed is not None and boundary is not None else None,
            "token_overrun": observed_overrun if complete else None,
            "observed_token_overrun": observed_overrun,
            "final_usage_evidence": final_usage_evidence if complete else None,
        }
