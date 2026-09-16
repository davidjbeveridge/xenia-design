"""Small, JSON-friendly models used by the Xenia runtime adapters.

The runtime intentionally keeps these models independent of the contract module:
they describe an in-flight, bounded request rather than a persisted lifecycle
record.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Optional


@dataclass(frozen=True)
class UsageTelemetry:
    requested_model: Optional[str] = None
    actual_model: Optional[str] = None
    requested_effort: Optional[str] = None
    actual_effort: Optional[str] = None
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    status: str = "unknown"

    def as_dict(self) -> dict[str, Any]:
        return {"requested_model": self.requested_model, "actual_model": self.actual_model,
                "requested_effort": self.requested_effort, "actual_effort": self.actual_effort,
                "input_tokens": self.input_tokens, "output_tokens": self.output_tokens,
                "total_tokens": self.total_tokens, "status": self.status}


@dataclass(frozen=True)
class RoutingDecision:
    route: str
    requested_model: str
    requested_effort: str
    reason: str
    failure_record: Optional[str] = None

    def as_dict(self) -> dict[str, Any]:
        return {"route": self.route, "requested_model": self.requested_model,
                "requested_effort": self.requested_effort, "reason": self.reason,
                "failure_record": self.failure_record}


@dataclass(frozen=True)
class ModelRequest:
    packet: Mapping[str, Any]
    packet_hash: str
    requested_model: str
    requested_effort: str
    max_output_tokens: int = 2048
    max_output_bytes: int = 16_384
    failure_record: Optional[str] = None
    response_format: Optional[Mapping[str, Any]] = None


@dataclass(frozen=True)
class ModelResponse:
    text: str
    packet_hash: str
    telemetry: UsageTelemetry = field(default_factory=UsageTelemetry)
    completed: bool = True
    latency_ms: Optional[int] = None
    attempts: int = 1


@dataclass(frozen=True)
class Snippet:
    path: str
    start_line: int
    end_line: int
    text: str
    sha256: str
    untrusted: bool = True

    def as_dict(self) -> dict[str, Any]:
        return {"path": self.path, "start_line": self.start_line,
                "end_line": self.end_line, "text": self.text,
                "sha256": self.sha256, "untrusted": self.untrusted}
