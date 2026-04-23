"""
Log fetching and analysis tool implementations.
"""
from datetime import datetime, timedelta
import random


MOCK_LOGS: dict[str, dict] = {
    "payment-service": {
        "log_lines": [
            "[2026-04-23T14:23:01Z] ERROR Connection pool exhausted: all 50 connections in use (timeout after 5000ms)",
            "[2026-04-23T14:23:05Z] ERROR Failed to acquire DB connection for transaction TX-8823: pool_timeout",
            "[2026-04-23T14:23:07Z] ERROR PostgreSQL query timeout after 3000ms: SELECT * FROM payments WHERE...",
            "[2026-04-23T14:23:09Z] ERROR HTTP 503 returned to client: upstream database unavailable",
            "[2026-04-23T14:23:11Z] WARN  Retry attempt 3/3 for payment processing - circuit breaker OPEN",
            "[2026-04-23T14:23:12Z] ERROR Circuit breaker OPEN for db-payment-primary after 5 consecutive failures",
            "[2026-04-23T14:23:15Z] ERROR Request ID req-99234: latency 2847ms exceeded SLA threshold of 500ms",
            "[2026-04-23T14:23:18Z] ERROR RDS connection error: too many connections (current: 498, max: 500)",
        ],
        "detected_patterns": [
            "DB_CONNECTION_POOL_EXHAUSTION",
            "CIRCUIT_BREAKER_OPEN",
            "SLA_BREACH",
            "RDS_MAX_CONNECTIONS",
        ],
        "severity": "critical",
    },
    "auth-service": {
        "log_lines": [
            "[2026-04-23T14:20:01Z] ERROR OOMKilled: container auth-service-container exceeded memory limit 2048Mi",
            "[2026-04-23T14:20:03Z] ERROR Pod auth-service-7f8d9-xkz2p restarted (restart count: 7)",
            "[2026-04-23T14:20:05Z] ERROR CrashLoopBackOff: back-off 5m0s restarting failed container",
            "[2026-04-23T14:20:08Z] WARN  JWT token cache growing unbounded: current size 1.8GB",
            "[2026-04-23T14:20:10Z] ERROR Failed to load JWT validation keys: out of memory",
            "[2026-04-23T14:20:12Z] ERROR Heap allocation failed: Cannot allocate memory (size=524288)",
            "[2026-04-23T14:20:15Z] ERROR SIGSEGV received - process dumped core",
        ],
        "detected_patterns": [
            "OOM_KILLED",
            "CRASH_LOOP_BACKOFF",
            "MEMORY_LEAK",
            "POD_RESTART_LOOP",
        ],
        "severity": "critical",
    },
    "api-gateway": {
        "log_lines": [
            "[2026-04-23T14:25:01Z] ERROR upstream connect error or disconnect/reset before headers. retried and the latest reset reason: connection failure",
            "[2026-04-23T14:25:02Z] ERROR HTTP 503 Service Unavailable: inventory-service unreachable after 3 retries",
            "[2026-04-23T14:25:03Z] ERROR HTTP 503 Service Unavailable: payment-service circuit breaker open",
            "[2026-04-23T14:25:04Z] ERROR Downstream timeout: inventory-service did not respond within 10s",
            "[2026-04-23T14:25:05Z] WARN  Error rate 15.2% exceeds threshold 5% - entering degraded mode",
            "[2026-04-23T14:25:07Z] ERROR Failed health check for upstream: payment-service (3/3 failures)",
            "[2026-04-23T14:25:09Z] ERROR 5xx response rate spike: 892 errors in last 60 seconds",
        ],
        "detected_patterns": [
            "UPSTREAM_SERVICE_FAILURE",
            "CONNECTION_FAILURE",
            "CIRCUIT_BREAKER_OPEN",
            "5XX_SPIKE",
        ],
        "severity": "high",
    },
    "inventory-service": {
        "log_lines": [
            "[2026-04-23T14:24:01Z] INFO  Health check passed: all systems nominal",
            "[2026-04-23T14:24:05Z] INFO  Processed 89 requests in last 60s, avg latency 18ms",
            "[2026-04-23T14:24:10Z] INFO  Cache hit rate: 94.2%",
            "[2026-04-23T14:24:15Z] DEBUG Database query executed in 12ms: SELECT inventory...",
        ],
        "detected_patterns": [],
        "severity": "none",
    },
    "checkout-service": {
        "log_lines": [
            "[2026-04-23T14:22:01Z] WARN  CPU throttling detected: container throttled for 850ms in last 1s",
            "[2026-04-23T14:22:03Z] WARN  Request queue depth: 1847 (max: 2000) - approaching limit",
            "[2026-04-23T14:22:05Z] WARN  HPA at maximum replicas (10/10): cannot scale further",
            "[2026-04-23T14:22:07Z] ERROR Request timeout: checkout workflow exceeded 30s for order ORD-77234",
            "[2026-04-23T14:22:09Z] WARN  Thread pool exhaustion: 512/512 threads active",
            "[2026-04-23T14:22:11Z] ERROR HTTP 429 Too Many Requests: rate limiter activated",
        ],
        "detected_patterns": [
            "CPU_THROTTLING",
            "HPA_MAX_REPLICAS",
            "REQUEST_TIMEOUT",
            "THREAD_POOL_EXHAUSTION",
        ],
        "severity": "high",
    },
}

DEFAULT_LOGS = {
    "log_lines": ["[INFO] Service operating normally. No errors detected."],
    "detected_patterns": [],
    "severity": "none",
}


def get_logs(service_name: str, time_range: str, level: str = "ERROR") -> dict:
    """
    Fetch and analyze logs for a given service.
    Detects patterns like OOMKilled, CrashLoopBackOff, connection timeouts.
    """
    try:
        log_data = None
        for key, data in MOCK_LOGS.items():
            if key in service_name.lower() or service_name.lower() in key:
                log_data = data.copy()
                break

        if log_data is None:
            log_data = DEFAULT_LOGS.copy()

        # Filter logs by level if specified
        filtered_lines = log_data["log_lines"]
        if level not in ("ALL", "DEBUG"):
            level_priority = {"ERROR": 0, "WARN": 1, "INFO": 2, "DEBUG": 3}
            min_priority = level_priority.get(level, 0)
            filtered_lines = [
                line for line in log_data["log_lines"]
                if any(
                    f"] {lvl}" in line
                    for lvl, pri in level_priority.items()
                    if pri <= min_priority
                )
            ]

        return {
            "service_name": service_name,
            "time_range": time_range,
            "level_filter": level,
            "timestamp": datetime.utcnow().isoformat(),
            "log_count": len(filtered_lines),
            "log_lines": filtered_lines,
            "detected_patterns": log_data["detected_patterns"],
            "severity": log_data["severity"],
            "source": "kubectl_logs_mock",
        }
    except Exception as e:
        return {"error": str(e), "service_name": service_name, "time_range": time_range}
