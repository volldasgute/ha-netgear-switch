"""Throughput of the last two hours, kept in memory only."""

from __future__ import annotations

from collections import deque

from .model import SwitchState

WINDOW = 7200
MAX_POINTS = 240

type Rates = dict[int, tuple[float | None, float | None]]


class History:
    """Recent rates of all ports. Older points and points too close together are left out."""

    def __init__(self) -> None:
        """Initialize an empty history."""
        self._points: deque[tuple[int, Rates]] = deque(maxlen=MAX_POINTS)

    def add(self, now: float, state: SwitchState) -> None:
        """Add the rates of one poll."""
        at = int(now)
        # With very short polling intervals, every 30 seconds is enough for the chart.
        if self._points and 0 <= at - self._points[-1][0] < WINDOW // MAX_POINTS - 2:
            return
        self._points.append(
            (at, {n: (p.rx_rate, p.tx_rate) for n, p in state.ports.items()})
        )
        while self._points[0][0] < at - WINDOW:
            self._points.popleft()

    def total(self) -> list[list[float | None]]:
        """Time and received Mbit/s of all ports together."""
        points: list[list[float | None]] = []
        for at, rates in self._points:
            known = [rx for rx, _ in rates.values() if rx is not None]
            points.append([at, round(sum(known), 2) if known else None])
        return points

    def port(self, number: int | None) -> list[list[float | None]]:
        """Time, received and sent Mbit/s of one port."""
        return [[at, *rates[number]] for at, rates in self._points if number in rates]
