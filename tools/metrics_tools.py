"""
Prometheus/metrics tool implementations with realistic mock data.
"""
import time
import random
from datetime import datetime


# Mock data scenarios keyed by service name patterns
MOCK_METRICS: dict[str, dict] = {
    "payment-service": {
        "cpu_percent": 72.4,
        "memory_mb": 1843,
        "memory_limit_mb": 2048,
        "latency_p50_ms": 850,
        "latency_p99_ms": 2847,
        "error_rate_percent": 8.3,
        "rps": 342,
        "status": "degraded",
        "anomaly": "HIGH_LATENCY_DB_SATURATION",
    },
    "auth-service": {
        "cpu_percent": 45.2,
        "memory_mb": 2010,
        "memory_limit_mb": 2048,
        "latency_p50_ms": 120,
        "latency_p99_ms": 450,
        "error_rate_percent": 2.1,
        "rps": 180,
        "status": "critical",
        "anomaly": "OOM_PRESSURE",
    },
    "api-gateway": {
        "cpu_percent": 38.7,
        "memory_mb": 512,
        "memory_limit_mb": 1024,
        "latency_p50_ms": 45,
        "latency_p99_ms": 890,
        "error_rate_percent": 15.2,
        "rps": 2100,
        "status": "degraded",
        "anomaly": "UPSTREAM_FAILURE",
    },
    "inventory-service": {
        "cpu_percent": 12.3,
        "memory_mb": 256,
        "memory_limit_mb": 512,
        "latency_p50_ms": 18,
        "latency_p99_ms": 45,
        "error_rate_percent": 0.1,
        "rps": 89,
        "status": "healthy",
        "anomaly": None,
    },
    "checkout-service": {
        "cpu_percent": 94.8,
        "memory_mb": 1750,
        "memory_limit_mb": 2048,
        "latency_p50_ms": 320,
        "latency_p99_ms": 1200,
        "error_rate_percent": 3.4,
        "rps": 890,
        "status": "warning",
        "anomaly": "HPA_MAXED_CPU_SATURATION",
    },
}

DEFAULT_METRICS = {
    "cpu_percent": round(random.uniform(10, 30), 1),
    "memory_mb": random.randint(128, 512),
    "memory_limit_mb": 1024,
    "latency_p50_ms": random.randint(10, 50),
    "latency_p99_ms": random.randint(50, 150),
    "error_rate_percent": round(random.uniform(0, 0.5), 2),
    "rps": random.randint(10, 200),
    "status": "healthy",
    "anomaly": None,
}


def get_metrics(service_name: str, time_range: str) -> dict:
    """
    Query Prometheus metrics for a service.
    Returns CPU, memory, latency, error rate, and RPS.
    """
    try:
        # Find matching mock data
        metrics = None
        for key, data in MOCK_METRICS.items():
            if key in service_name.lower() or service_name.lower() in key:
                metrics = data.copy()
                break

        if metrics is None:
            metrics = DEFAULT_METRICS.copy()

        # Add slight randomness for realism
        jitter = random.uniform(0.95, 1.05)
        metrics["latency_p99_ms"] = int(metrics["latency_p99_ms"] * jitter)
        metrics["error_rate_percent"] = round(metrics["error_rate_percent"] * jitter, 2)

        return {
            "service_name": service_name,
            "time_range": time_range,
            "timestamp": datetime.utcnow().isoformat(),
            "metrics": {
                "cpu_percent": metrics["cpu_percent"],
                "memory_mb": metrics["memory_mb"],
                "memory_limit_mb": metrics["memory_limit_mb"],
                "memory_utilization_percent": round(
                    (metrics["memory_mb"] / metrics["memory_limit_mb"]) * 100, 1
                ),
                "latency_p50_ms": metrics["latency_p50_ms"],
                "latency_p99_ms": metrics["latency_p99_ms"],
                "error_rate_percent": metrics["error_rate_percent"],
                "rps": metrics["rps"],
            },
            "status": metrics["status"],
            "detected_anomaly": metrics["anomaly"],
            "source": "prometheus_mock",
        }
    except Exception as e:
        return {"error": str(e), "service_name": service_name, "time_range": time_range}
