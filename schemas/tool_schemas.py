"""
All Anthropic tool JSON schemas for the incident management agent.
"""

GET_METRICS_SCHEMA = {
    "name": "get_metrics",
    "description": (
        "Query Prometheus metrics for a given service. Returns CPU, memory, latency, "
        "error rate, and requests per second. Always call this before diagnosing an incident."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "service_name": {
                "type": "string",
                "description": "Name of the Kubernetes service/deployment to query metrics for (e.g., 'payment-service')",
            },
            "time_range": {
                "type": "string",
                "description": "Time range for the query (e.g., '5m', '15m', '1h', '24h')",
            },
        },
        "required": ["service_name", "time_range"],
    },
}

GET_LOGS_SCHEMA = {
    "name": "get_logs",
    "description": (
        "Fetch and analyze logs for a given service. Detects critical patterns like "
        "OOMKilled, CrashLoopBackOff, connection timeouts, and 5xx errors. "
        "Always call this before diagnosing an incident."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "service_name": {
                "type": "string",
                "description": "Name of the Kubernetes service to fetch logs for",
            },
            "time_range": {
                "type": "string",
                "description": "Time range for log retrieval (e.g., '5m', '15m', '1h')",
            },
            "level": {
                "type": "string",
                "enum": ["ERROR", "WARN", "INFO", "DEBUG", "ALL"],
                "description": "Log level filter. Defaults to ERROR for incident investigation.",
            },
        },
        "required": ["service_name", "time_range"],
    },
}

DESCRIBE_K8S_RESOURCE_SCHEMA = {
    "name": "describe_k8s_resource",
    "description": (
        "Get detailed status of a Kubernetes resource including conditions, events, "
        "resource limits, and replica counts. MUST be called before any restart or rollback operation."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "resource_type": {
                "type": "string",
                "enum": ["Deployment", "Pod", "Service", "HPA", "StatefulSet", "DaemonSet"],
                "description": "Type of Kubernetes resource to describe",
            },
            "name": {
                "type": "string",
                "description": "Name of the resource",
            },
            "namespace": {
                "type": "string",
                "description": "Kubernetes namespace (e.g., 'default', 'production', 'staging')",
            },
        },
        "required": ["resource_type", "name", "namespace"],
    },
}

RESTART_K8S_POD_SCHEMA = {
    "name": "restart_k8s_pod",
    "description": (
        "Restart a specific Kubernetes pod by deleting it (Kubernetes will recreate it). "
        "SAFETY: Only executes when confirmed=True. Always call describe_k8s_resource first."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "pod_name": {
                "type": "string",
                "description": "Full name of the pod to restart (e.g., 'payment-service-7f8d9-xkz2p')",
            },
            "namespace": {
                "type": "string",
                "description": "Kubernetes namespace where the pod is running",
            },
            "confirmed": {
                "type": "boolean",
                "description": "Must be explicitly set to true to execute the restart. Safety gate.",
            },
        },
        "required": ["pod_name", "namespace", "confirmed"],
    },
}

SCALE_K8S_DEPLOYMENT_SCHEMA = {
    "name": "scale_k8s_deployment",
    "description": (
        "Scale a Kubernetes deployment to a specified number of replicas. "
        "SAFETY: replicas must be between 1 and 20. Use for traffic spikes where HPA is maxed out."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "deployment_name": {
                "type": "string",
                "description": "Name of the Kubernetes deployment to scale",
            },
            "namespace": {
                "type": "string",
                "description": "Kubernetes namespace of the deployment",
            },
            "replicas": {
                "type": "integer",
                "minimum": 1,
                "maximum": 20,
                "description": "Target number of replicas (must be between 1 and 20)",
            },
            "reason": {
                "type": "string",
                "description": "Reason for scaling (for audit log)",
            },
        },
        "required": ["deployment_name", "namespace", "replicas"],
    },
}

ROLLBACK_DEPLOYMENT_SCHEMA = {
    "name": "rollback_deployment",
    "description": (
        "Roll back a Kubernetes deployment to the previous revision using kubectl rollout undo. "
        "SAFETY: Requires confirmed=True. Only use when recent deployment correlates with incident."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "deployment_name": {
                "type": "string",
                "description": "Name of the deployment to roll back",
            },
            "namespace": {
                "type": "string",
                "description": "Kubernetes namespace of the deployment",
            },
            "confirmed": {
                "type": "boolean",
                "description": "Must be explicitly set to true to execute the rollback. Safety gate.",
            },
        },
        "required": ["deployment_name", "namespace", "confirmed"],
    },
}

CHECK_AWS_HEALTH_SCHEMA = {
    "name": "check_aws_health",
    "description": (
        "Check AWS service health status via AWS Health API. "
        "Use when you suspect infrastructure-level issues affecting your services."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "service": {
                "type": "string",
                "enum": ["RDS", "ElastiCache", "EKS", "ALB", "S3", "EC2", "ALL"],
                "description": "AWS service to check health for",
            },
        },
        "required": ["service"],
    },
}

SEND_SLACK_MESSAGE_SCHEMA = {
    "name": "send_slack_message",
    "description": (
        "Send a formatted notification to a Slack channel. "
        "Always use for CRITICAL and HIGH severity incidents."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "channel": {
                "type": "string",
                "description": "Slack channel name (e.g., '#incidents', '#oncall-alerts')",
            },
            "message": {
                "type": "string",
                "description": "Message content to send. Include key findings and actions taken.",
            },
            "severity": {
                "type": "string",
                "enum": ["critical", "high", "medium", "low", "resolved"],
                "description": "Severity level which determines emoji and formatting",
            },
        },
        "required": ["channel", "message", "severity"],
    },
}

ALL_TOOL_SCHEMAS = [
    GET_METRICS_SCHEMA,
    GET_LOGS_SCHEMA,
    DESCRIBE_K8S_RESOURCE_SCHEMA,
    RESTART_K8S_POD_SCHEMA,
    SCALE_K8S_DEPLOYMENT_SCHEMA,
    ROLLBACK_DEPLOYMENT_SCHEMA,
    CHECK_AWS_HEALTH_SCHEMA,
    SEND_SLACK_MESSAGE_SCHEMA,
]

TOOL_NAMES = {schema["name"] for schema in ALL_TOOL_SCHEMAS}
