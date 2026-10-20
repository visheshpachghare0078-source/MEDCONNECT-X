"""Low-cardinality request metrics for a private Prometheus scrape."""

from __future__ import annotations

import threading
from collections import defaultdict


_BUCKETS = (0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0)


class RequestMetrics:
    """Keep bounded aggregates keyed only by route templates and HTTP status."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counts: dict[tuple[str, str, str], int] = defaultdict(int)
        self._sums: dict[tuple[str, str], float] = defaultdict(float)
        self._bucket_counts: dict[tuple[str, str, float], int] = defaultdict(int)

    def observe(self, method: str, route: str, status_code: int, duration_seconds: float) -> None:
        key = (method or "unknown", route or "unmatched", f"{status_code // 100}xx")
        with self._lock:
            self._counts[key] += 1
            self._sums[key[:2]] += duration_seconds
            for bucket in _BUCKETS:
                if duration_seconds <= bucket:
                    self._bucket_counts[(key[0], key[1], bucket)] += 1

    def render(self) -> str:
        """Render Prometheus text without exposing identities or request data."""
        lines = [
            "# HELP medconnect_http_requests_total Completed HTTP requests.",
            "# TYPE medconnect_http_requests_total counter",
        ]
        with self._lock:
            counts = dict(self._counts)
            sums = dict(self._sums)
            buckets = dict(self._bucket_counts)
        for (method, route, status_class), count in sorted(counts.items()):
            labels = _labels(method, route)
            lines.append(
                f'medconnect_http_requests_total{{{labels},status_class="{status_class}"}} {count}'
            )
        lines.extend(
            [
                "# HELP medconnect_http_request_duration_seconds HTTP request duration.",
                "# TYPE medconnect_http_request_duration_seconds histogram",
            ]
        )
        series = sorted(sums)
        for method, route in series:
            labels = _labels(method, route)
            for bucket in _BUCKETS:
                count = buckets.get((method, route, bucket), 0)
                lines.append(
                    f'medconnect_http_request_duration_seconds_bucket{{{labels},le="{bucket:g}"}} {count}'
                )
            request_count = sum(
                count
                for (count_method, count_route, _), count in counts.items()
                if count_method == method and count_route == route
            )
            lines.append(
                f'medconnect_http_request_duration_seconds_bucket{{{labels},le="+Inf"}} {request_count}'
            )
            lines.append(
                f"medconnect_http_request_duration_seconds_sum{{{labels}}} {sums[(method, route)]:.6f}"
            )
            lines.append(
                f"medconnect_http_request_duration_seconds_count{{{labels}}} {request_count}"
            )
        return "\n".join(lines) + "\n"


def _labels(method: str, route: str) -> str:
    escaped_route = route.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    escaped_method = method.replace('"', '\\"')
    return f'method="{escaped_method}",route="{escaped_route}"'


request_metrics = RequestMetrics()
