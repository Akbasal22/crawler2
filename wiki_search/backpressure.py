"""Track which limit is active (queue depth, RPS implicit in fetcher, max pages)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Optional

Active = Literal["queue", "max_pages", None]


@dataclass
class BackPressureController:
    max_queue_depth: int
    max_pages: Optional[int]

    active: Optional[Active] = None

    def refresh(self, queue_depth: int, pages_indexed: int) -> None:
        if self.max_pages is not None and pages_indexed >= self.max_pages:
            self.active = "max_pages"
            return
        if queue_depth >= self.max_queue_depth:
            self.active = "queue"
            return
        self.active = None

    def can_enqueue(self, queue_depth: int, pages_indexed: int) -> bool:
        self.refresh(queue_depth, pages_indexed)
        if self.max_pages is not None and pages_indexed >= self.max_pages:
            return False
        return queue_depth < self.max_queue_depth
