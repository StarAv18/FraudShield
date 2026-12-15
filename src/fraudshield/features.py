from math import asin, cos, log1p, pi, radians, sin, sqrt


def vector(t, amount, merchant, category, home, location, history, fallback=50):
    # History tuples are (timestamp, dollars, merchant).
    prior = [((t - s).total_seconds(), a, m) for s, a, m in history if s < t]
    recent = [a for age, a, _ in prior if age <= 2592000]
    mean = sum(recent) / len(recent) if recent else fallback
    x, y = map(radians, home)
    u, v = map(radians, location)
    dist = 12742 * asin(
        sqrt(min(1, sin((x - u) / 2) ** 2 + cos(x) * cos(u) * sin((y - v) / 2) ** 2))
    )
    h = t.hour * pi / 12
    return {
        "category": category,
        "log_amount": log1p(amount),
        "hour_sin": sin(h),
        "hour_cos": cos(h),
        "weekday": t.weekday(),
        "km": dist,
        "five": sum(age <= 300 for age, *_ in prior),
        "day": sum(age <= 86400 for age, *_ in prior),
        "gap": min((age for age, *_ in prior), default=-1),
        "mean": mean,
        "ratio": amount / max(mean, 0.01),
        "cold": int(not recent),
        "new": int(all(m != merchant for _, _, m in prior)),
    }


def fixture(f):
    parts = {
        "Amount relative to history": min(0.53, 0.043 * f["ratio"]),
        "Rapid payments": min(0.52, 0.18 * f["five"]),
        "Distant merchant": 0.31 * (f["km"] > 500),
        "Unfamiliar merchant": 0.08 * f["new"],
        "Limited history": 0.05 * f["cold"],
    }
    return round(min(0.99, 0.025 + sum(parts.values())), 4), parts


def action(s, l, h):
    return "Block" if s >= h else "Review" if s >= l else "Approve"
