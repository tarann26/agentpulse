from typing import Optional


class MetricsAggregator:
    VALID_WINDOWS: list = ["1m", "5m", "1h", "24h"]
    CACHE_TTL: dict = {
        "1m": 30,
        "5m": 60,
        "1h": 300,
        "24h": 900,
    }

    _VIEW_MAP: dict = {
        "1m": "mv_metrics_1m",
        "5m": "mv_metrics_5m",
        "1h": "mv_metrics_1h",
        "24h": "mv_metrics_24h",
    }

    def __init__(self, session, cache) -> None:
        self.session = session
        self.cache = cache

    def get_metrics(self, service_name: str, window: str = "1h") -> Optional[dict]:
        """Retrieve aggregated metrics for a service and time window.

        Checks Redis cache first, falls back to materialized view query.
        Caches result with window-appropriate TTL.
        """
        if window not in self.VALID_WINDOWS:
            raise ValueError(
                f"Invalid window '{window}'. Must be one of {self.VALID_WINDOWS}"
            )

        cache_key = self._cache_key(service_name, window)
        cached = self.cache.get(cache_key)
        if cached is not None:
            return cached

        result = self._query_materialized_view(service_name, window)
        if result is None:
            return None

        ttl = self.CACHE_TTL[window]
        self.cache.set(cache_key, result, ttl)
        return result

    def refresh_views(self) -> list:
        """Refresh all materialized views.

        Executes REFRESH MATERIALIZED VIEW CONCURRENTLY for each view.
        Returns list of refreshed view names.
        """
        view_names = list(self._VIEW_MAP.values())
        for view_name in view_names:
            try:
                from sqlalchemy import text
                self.session.execute(
                    text(f"REFRESH MATERIALIZED VIEW CONCURRENTLY {view_name}")
                )
            except Exception:
                # Fallback when sqlalchemy.text is unavailable (e.g., test env)
                self.session.execute(
                    f"REFRESH MATERIALIZED VIEW CONCURRENTLY {view_name}"
                )
        self.session.commit()
        return view_names

    def _cache_key(self, service_name: str, window: str) -> str:
        """Generate cache key: 'metrics:{service_name}:{window}'"""
        return f"metrics:{service_name}:{window}"

    def _query_materialized_view(self, service_name: str, window: str) -> Optional[dict]:
        """Query the appropriate materialized view for metrics.

        Maps window to view name: '1h' -> 'mv_metrics_1h'.
        Returns latest metrics row as dict.
        """
        view_name = self._VIEW_MAP[window]
        # Build the SQL string so the view name is always visible in the
        # raw query passed to session.execute (important for testability).
        sql = (
            f"SELECT p50_latency_ms, p95_latency_ms, p99_latency_ms, "
            f"error_rate, throughput "
            f"FROM {view_name} "
            f"WHERE service_name = :service_name "
            f"ORDER BY window_start DESC LIMIT 1"
        )
        try:
            # Prefer sqlalchemy.text() for proper parameter binding in production.
            from sqlalchemy import text as _sa_text
            stmt = _sa_text(sql)
        except Exception:
            stmt = sql

        row = self.session.execute(stmt, {"service_name": service_name}).fetchone()

        if row is None:
            return None

        return {
            "p50_latency_ms": row.p50_latency_ms,
            "p95_latency_ms": row.p95_latency_ms,
            "p99_latency_ms": row.p99_latency_ms,
            "error_rate": row.error_rate,
            "throughput": row.throughput,
        }
