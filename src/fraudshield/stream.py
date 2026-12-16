"""One chronological transformer for replay and online requests."""

import math
from collections import Counter, deque
from datetime import UTC, datetime

CATEGORIES = [
    "entertainment",
    "food_dining",
    "gas_transport",
    "grocery_net",
    "grocery_pos",
    "health_fitness",
    "home",
    "kids_pets",
    "misc_net",
    "misc_pos",
    "personal_care",
    "shopping_net",
    "shopping_pos",
    "travel",
]
NAMES = [
    "amount",
    "log_amount",
    "hour",
    "weekday",
    "weekend",
    "sin",
    "cos",
    "latitude",
    "longitude",
    "km",
    "mean",
    "sd",
    "ratio",
    "z",
    "five",
    "half_hour",
    "hour_count",
    "six",
    "day",
    "week",
    "month",
    "sum7",
    "sum30",
    "minutes",
    "previous",
    "peak24",
    "peak7",
    "new_merchant",
    "new_category",
    "unusual_hour",
    "geo_delta",
    "cold",
    "mean7",
    *CATEGORIES,
]


class State:
    def __init__(self):
        self.windows = [deque() for _ in range(7)]
        self.merchants = Counter()
        self.categories = Counter()
        self.hours = Counter()
        self.total = self.squares = self.distance = self.week = 0.0
        self.last = None

    def advance(self, t):
        for i, (q, size) in enumerate(
            zip(
                self.windows,
                (300, 1800, 3600, 21600, 86400, 604800, 2592000),
                strict=True,
            )
        ):
            while q and q[0][0] < t - size:
                _, a, m, c, h, d = q.popleft()
                if i == 5:
                    self.week -= a
                if i == 6:
                    self.total -= a
                    self.squares -= a * a
                    self.distance -= d
                    for counter, k in (
                        (self.hours, h),
                        (self.merchants, m),
                        (self.categories, c),
                    ):
                        counter[k] -= 1
                        if not counter[k]:
                            del counter[k]

    def add(self, t, a, m, c, h, d):
        row = (t, a, m, c, h, d)
        for q in self.windows:
            q.append(row)
        self.last = row
        self.total += a
        self.week += a
        self.squares += a * a
        self.distance += d
        self.merchants[m] += 1
        self.categories[c] += 1
        self.hours[h] += 1

    def query(self, t, a, m, c, lat, lon, u, v):
        self.advance(t)
        dt = datetime.fromtimestamp(t, UTC)
        h = dt.hour
        r = math.radians
        d = 12742 * math.asin(
            math.sqrt(
                min(
                    1,
                    math.sin(r(lat - u) / 2) ** 2
                    + math.cos(r(lat)) * math.cos(r(u)) * math.sin(r(lon - v) / 2) ** 2,
                )
            )
        )
        n = len(self.windows[-1])
        w = len(self.windows[-2])
        mean = round(self.total / n, 4) if n else 50.0
        sd = (
            round(math.sqrt(max(0, self.squares / n - (self.total / n) ** 2)), 4)
            if n
            else 0.0
        )
        angle = h * math.pi / 12
        return [
            a,
            math.log1p(a),
            h,
            dt.weekday(),
            int(dt.weekday() > 4),
            math.sin(angle),
            math.cos(angle),
            u,
            v,
            d,
            mean,
            sd,
            a / max(1, mean),
            (a - mean) / max(1, sd),
            *map(len, self.windows),
            round(self.week, 2),
            round(self.total, 2),
            (t - self.last[0]) // 60 if self.last else -1,
            self.last[1] if self.last else 0,
            max((x[1] for x in self.windows[4]), default=0),
            max((x[1] for x in self.windows[5]), default=0),
            int(not self.merchants[m]),
            int(not self.categories[c]),
            int(not self.hours[h]),
            abs(d - self.distance / n) if n else 0,
            int(not n),
            round(self.week / w, 2) if w else 0,
            *[int(c == k) for k in CATEGORIES],
        ]


def replay(rows):
    state = State()
    pending = []
    for row in rows:
        t, a, m, c, *_ = row
        if pending and pending[0][0] != t:
            for item in pending:
                state.add(*item)
            pending = []
        f = state.query(*row)
        pending.append((t, a, m, c, f[2], f[9]))
        yield f
