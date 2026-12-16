"""Risk context from completed timestamps only, with no labels at serving time."""

from bisect import bisect_right
from collections import deque

from .release import f32
from .stream import NAMES

EXTRA = [
    "night",
    "prior_risk",
    "risk_peak24",
    "risk_peak72",
    "risk_sum24",
    "risk_count72",
    "prior_night",
    "recent_high_amount",
]
EDGES = [
    5,
    10,
    15,
    20,
    25,
    30,
    35,
    40,
    45,
    50,
    60,
    70,
    80,
    90,
    100,
    125,
    150,
    175,
    200,
    250,
    300,
    350,
    400,
    450,
    500,
    550,
    600,
    650,
    700,
    750,
    800,
    850,
    900,
    950,
    1000,
    1100,
    1250,
    1500,
]


def bucket(x):
    night = int(x[2] >= 22 or x[2] < 4)
    cat = next(i for i, v in enumerate(x[33 : len(NAMES)]) if v)
    return (2 * cat + night) * (len(EDGES) + 1) + bisect_right(EDGES, f32(x[0]))


def contexts(rows, table):
    recent = deque()
    pending = []
    for t, x in rows:
        if pending and pending[0][0] != t:
            recent.extend(pending)
            pending = []
        while recent and recent[0][0] < t - 259200:
            recent.popleft()
        day = [q[1] for q in recent if q[0] >= t - 86400]
        night = int(x[2] >= 22 or x[2] < 4)
        yield [
            night,
            recent[-1][1] if recent else 0,
            max(day, default=0),
            max((q[1] for q in recent), default=0),
            sum(day),
            sum(q[1] >= 0.1 for q in recent),
            recent[-1][2] if recent else 0,
            sum(q[3] >= 500 for q in recent),
        ]
        pending.append((t, table[bucket(x)], night, x[0]))
