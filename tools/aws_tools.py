"""
AWS health check tool implementations.
"""
from datetime import datetime, timedelta


MOCK_AWS_HEALTH: dict[str, dict] = {
    "RDS": {
        "status": "DEGRADED",
        "service_name": "Amazon Relational Database Service",
        "recent_events": [
            {
                "event_id": "evt-rds-2026-042301",
                "event_type": "ISSUE",
                "status": "open",
                "start_time": "2026-04-23T14:15:00Z",
                "description": "We are investigating increased database connection errors and elevated latency for RDS instances in us-east-1. Connection limit exhaustion observed on multi-tenant Aurora clusters.",
                "affected_resources": ["db-payment-primary", "db-payment-replica-1"],
            }
        ],
        "affected_regions": ["us-east-1"],
        "event_count": 1,
    },
    "ElastiCache": {
        "status": "HEALTHY",
        "service_name": "Amazon ElastiCache",
        "recent_events": [],
        "affected_regions": [],
        "event_count": 0,
    },
    "EKS": {
        "status": "HEALTHY",
        "service_name": "Amazon Elastic Kubernetes Service",
        "recent_events": [],
        "affected_regions": [],
        "event_count": 0,
    },
    "ALB": {
        "status": "HEALTHY",
        "service_name": "Elastic Load Balancing",
        "recent_events": [],
        "affected_regions": [],
        "event_count": 0,
    },
    "S3": {
        "status": "HEALTHY",
        "service_name": "Amazon Simple Storage Service",
        "recent_events": [],
        "affected_regions": [],
        "event_count": 0,
    },
    "EC2": {
        "status": "HEALTHY",
        "service_name": "Amazon Elastic Compute Cloud",
        "recent_events": [],
        "affected_regions": [],
        "event_count": 0,
    },
}


def check_aws_health(service: str) -> dict:
    """
    Check AWS service health using AWS Health API (or mock).
    """
    try:
        if service == "ALL":
            results = {}
            for svc_name, data in MOCK_AWS_HEALTH.items():
                results[svc_name] = {
                    "status": data["status"],
                    "event_count": data["event_count"],
                    "affected_regions": data["affected_regions"],
                }
            return {
                "query": "ALL",
                "timestamp": datetime.utcnow().isoformat(),
                "services": results,
                "degraded_services": [
                    svc for svc, d in MOCK_AWS_HEALTH.items() if d["status"] != "HEALTHY"
                ],
                "source": "aws_health_mock",
            }

        health_data = MOCK_AWS_HEALTH.get(service.upper())
        if health_data is None:
            return {
                "error": f"Unknown AWS service: {service}",
                "known_services": list(MOCK_AWS_HEALTH.keys()),
            }

        return {
            "service": service.upper(),
            "service_name": health_data["service_name"],
            "status": health_data["status"],
            "timestamp": datetime.utcnow().isoformat(),
            "recent_events": health_data["recent_events"],
            "affected_regions": health_data["affected_regions"],
            "event_count": health_data["event_count"],
            "source": "aws_health_mock",
        }
    except Exception as e:
        return {"error": str(e), "service": service}
