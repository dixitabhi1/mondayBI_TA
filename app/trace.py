from typing import List


class TraceCollector:
    """
    Minimal helper to keep trace logic explicit and reusable.
    """

    def __init__(self):
        self._events: List[str] = []

    def add(self, message: str):
        self._events.append(message)

    def extend(self, messages: List[str]):
        self._events.extend(messages)

    def as_list(self) -> List[str]:
        return list(self._events)
