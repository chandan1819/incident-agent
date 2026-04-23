from .metrics_tools import get_metrics
from .logs_tools import get_logs
from .k8s_tools import (
    describe_k8s_resource,
    restart_k8s_pod,
    scale_k8s_deployment,
    rollback_deployment,
)
from .aws_tools import check_aws_health
from .comms_tools import send_slack_message

TOOL_REGISTRY = {
    "get_metrics": get_metrics,
    "get_logs": get_logs,
    "describe_k8s_resource": describe_k8s_resource,
    "restart_k8s_pod": restart_k8s_pod,
    "scale_k8s_deployment": scale_k8s_deployment,
    "rollback_deployment": rollback_deployment,
    "check_aws_health": check_aws_health,
    "send_slack_message": send_slack_message,
}

__all__ = [
    "get_metrics",
    "get_logs",
    "describe_k8s_resource",
    "restart_k8s_pod",
    "scale_k8s_deployment",
    "rollback_deployment",
    "check_aws_health",
    "send_slack_message",
    "TOOL_REGISTRY",
]
