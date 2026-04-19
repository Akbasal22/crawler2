"""Shared stop word list (agent_outputs/crawler_output.md)."""

from __future__ import annotations

_RAW = """
a about after all also an and any are as at be because been before
being between both but by can could did do does doing down during
each few for from further had has have having he her here hers
herself him himself his how if in into is it its itself just me
more most my myself no nor not of off on once only or other our
ours ourselves out over own same she should so some such than that
the their theirs them themselves then there these they this those
through to too under until up very was we were what when where
which while who whom why will with you your yours yourself
"""

STOP_WORDS: frozenset[str] = frozenset(_RAW.split())
