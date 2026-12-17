"""Structural protocols for substituting fakes in place of JARVISSystem."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, List, Optional, Protocol

if TYPE_CHECKING:
    from jarvis.core.config import JARVISConfig
    from jarvis.core.events import EventBus
    from jarvis.engine._stubs import InferenceEngine
    from jarvis.security.capabilities import CapabilityPolicy
    from jarvis.sessions.session import SessionStore
    from jarvis.tools._stubs import BaseTool
    from jarvis.tools.storage._stubs import MemoryBackend
    from jarvis.traces.collector import TraceCollector
    from jarvis.traces.store import TraceStore


class OrchestratorDeps(Protocol):
    """Minimum surface of JARVISSystem that QueryOrchestrator depends on.

    Tests can satisfy this with a lightweight class — no need to construct
    the full JARVISSystem dataclass or materialize every subsystem.
    """

    config: JARVISConfig
    bus: EventBus
    engine: InferenceEngine
    engine_key: str
    model: str
    agent_name: str
    tools: List[BaseTool]
    memory_backend: Optional[MemoryBackend]
    capability_policy: Optional[CapabilityPolicy]
    rate_limiter: Optional[Any]
    session_store: Optional[SessionStore]
    trace_store: Optional[TraceStore]
    trace_collector: Optional[TraceCollector]  # written by _run_agent

    # Optional attribute (getattr with default) — declared for type clarity.
    _skill_few_shot_examples: Any
