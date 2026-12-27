"""In-process performance metrics for requests and database queries."""
from __future__ import annotations

import re
import threading
import time
from collections import defaultdict, deque

_lock = threading.Lock()
START_TIME = time.time()

_requests: deque = deque(maxlen=5000)           # (ts, method, route, status, ms)
_route_stats: dict = defaultdict(lambda: {"count": 0, "total_ms": 0.0, "max_ms": 0.0, "errors": 0})
_queries: deque = deque(maxlen=5000)            # (ts, ms)
_query_stats: dict = defaultdict(lambda: {"count": 0, "total_ms": 0.0, "max_ms": 0.0})
_slow_queries: deque = deque(maxlen=50)
SLOW_QUERY_MS = 200.0

_ws = re.compile(r"\s+")
_lit = re.compile(r"'[^']*'|\b\d+\b")


def record_request(method: str, route: str, status: int, ms: float) -> None:
    with _lock:
        _requests.append((time.time(), method, route, status, ms))
        s = _route_stats[f"{method} {route}"]
        s["count"] += 1
        s["total_ms"] += ms
        s["max_ms"] = max(s["max_ms"], ms)
        if status >= 500:
            s["errors"] += 1


def _shape(sql: str) -> str:
    s = _ws.sub(" ", sql).strip()
    s = _lit.sub("?", s)
    return s[:300]


def record_query(sql: str, ms: float) -> None:
    shape = _shape(sql)
    with _lock:
        _queries.append((time.time(), ms))
        q = _query_stats[shape]
        q["count"] += 1
        q["total_ms"] += ms
        q["max_ms"] = max(q["max_ms"], ms)
        if ms >= SLOW_QUERY_MS:
            _slow_queries.appendleft({"at": time.time(), "ms": round(ms, 1), "sql": shape})


def _pct(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    v = sorted(values)
    k = min(len(v) - 1, int(round(p / 100 * (len(v) - 1))))
    return round(v[k], 1)


def request_summary(window_s: int = 300) -> dict:
    now = time.time()
    with _lock:
        recent = [r for r in _requests if now - r[0] <= window_s]
        routes = sorted(
            ({"route": k, "count": v["count"], "avg_ms": round(v["total_ms"] / v["count"], 1),
              "max_ms": round(v["max_ms"], 1), "errors": v["errors"]} for k, v in _route_stats.items()),
            key=lambda x: x["avg_ms"], reverse=True)[:15]
        # per-minute series for the last 30 minutes
        series = []
        for i in range(29, -1, -1):
            t0 = now - (i + 1) * 60
            t1 = now - i * 60
            bucket = [r[4] for r in _requests if t0 < r[0] <= t1]
            series.append({"t": int(t1), "count": len(bucket), "avg_ms": round(sum(bucket) / len(bucket), 1) if bucket else 0})
    ms = [r[4] for r in recent]
    return {
        "window_s": window_s,
        "requests": len(recent),
        "rpm": round(len(recent) / (window_s / 60), 1),
        "avg_ms": round(sum(ms) / len(ms), 1) if ms else 0,
        "p95_ms": _pct(ms, 95),
        "errors": sum(1 for r in recent if r[3] >= 500),
        "slowest_routes": routes,
        "series": series,
    }


def query_summary(window_s: int = 300) -> dict:
    now = time.time()
    with _lock:
        recent = [q[1] for q in _queries if now - q[0] <= window_s]
        top = sorted(({"sql": k, "count": v["count"], "avg_ms": round(v["total_ms"] / v["count"], 2),
                       "max_ms": round(v["max_ms"], 1), "total_ms": round(v["total_ms"], 1)}
                      for k, v in _query_stats.items()), key=lambda x: x["total_ms"], reverse=True)[:15]
        slow = list(_slow_queries)[:20]
    return {
        "queries": len(recent),
        "qps": round(len(recent) / window_s, 2),
        "avg_ms": round(sum(recent) / len(recent), 2) if recent else 0,
        "p95_ms": _pct(recent, 95),
        "slow_threshold_ms": SLOW_QUERY_MS,
        "top_queries": top,
        "slow_queries": slow,
    }


def reset() -> None:
    with _lock:
        _requests.clear(); _route_stats.clear(); _queries.clear(); _query_stats.clear(); _slow_queries.clear()
