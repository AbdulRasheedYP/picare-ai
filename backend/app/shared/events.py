"""Lightweight in-process domain event bus for decoupled module communication."""

from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TypeVar


@dataclass(frozen=True, slots=True)
class DomainEvent:
    """Base marker for immutable internal domain events."""


EventT = TypeVar("EventT", bound=DomainEvent)
EventHandler = Callable[..., Awaitable[None]]


class EventBus:
    """In-memory async pub/sub dispatcher for Modular Monolith domain events."""

    def __init__(self) -> None:
        self._handlers: dict[type[DomainEvent], list[EventHandler]] = defaultdict(list)

    def subscribe(
        self, event_type: type[EventT], handler: Callable[[EventT], Awaitable[None]]
    ) -> None:
        """Register an async handler for an event class."""
        self._handlers[event_type].append(handler)

    async def publish(self, event: DomainEvent) -> None:
        """Invoke all subscribed handlers sequentially for the event instance."""
        for handler in self._handlers.get(type(event), []):
            await handler(event)
