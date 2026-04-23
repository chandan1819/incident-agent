"""
Kubernetes tool implementations using mock data or real k8s client.
"""
from datetime import datetime, timedelta
import random
from config import config


MOCK_K8S_RESOURCES: dict[str, dict] = {
    "payment-service": {
        "Deployment": {
            "status": "Available",
            "ready_replicas": 3,
            "desired_replicas": 3,
            "updated_replicas": 3,
            "conditions": [
                {"type": "Available", "status": "True", "reason": "MinimumReplicasAvailable"},
                {"type": "Progressing", "status": "True", "reason": "NewReplicaSetAvailable"},
            ],
            "events": [
                {"type": "Warning", "reason": "BackOff", "message": "Back-off restarting failed container payment-service"},
                {"type": "Warning", "reason": "FailedMount", "message": "MountVolume.SetUp failed for volume db-secret"},
            ],
            "resource_limits": {"cpu": "1000m", "memory": "2048Mi"},
            "resource_requests": {"cpu": "500m", "memory": "1024Mi"},
            "image": "payment-service:v2.3.1",
            "revision": 12,
            "previous_revision": 11,
        }
    },
    "auth-service": {
        "Deployment": {
            "status": "Degraded",
            "ready_replicas": 0,
            "desired_replicas": 3,
            "updated_replicas": 3,
            "conditions": [
                {"type": "Available", "status": "False", "reason": "MinimumReplicasUnavailable"},
                {"type": "Progressing", "status": "True", "reason": "ReplicaSetUpdated"},
            ],
            "events": [
                {"type": "Warning", "reason": "OOMKilled", "message": "Container auth-service-container was OOM killed"},
                {"type": "Warning", "reason": "BackOff", "message": "Back-off restarting failed container (7 restarts)"},
                {"type": "Warning", "reason": "Failed", "message": "Error: OOMKilled"},
            ],
            "resource_limits": {"cpu": "500m", "memory": "2048Mi"},
            "resource_requests": {"cpu": "250m", "memory": "512Mi"},
            "image": "auth-service:v1.8.4",
            "revision": 8,
            "previous_revision": 7,
        },
        "Pod": {
            "name": "auth-service-7f8d9-xkz2p",
            "status": "CrashLoopBackOff",
            "restart_count": 7,
            "conditions": [
                {"type": "Ready", "status": "False", "reason": "ContainersNotReady"},
                {"type": "Initialized", "status": "True", "reason": ""},
            ],
            "events": [
                {"type": "Warning", "reason": "OOMKilled", "message": "Exceeded memory limit: 2048Mi"},
                {"type": "Warning", "reason": "BackOff", "message": "Back-off 5m0s restarting failed container"},
            ],
            "resource_limits": {"cpu": "500m", "memory": "2048Mi"},
            "node": "ip-10-0-1-45.ec2.internal",
        },
    },
    "checkout-service": {
        "Deployment": {
            "status": "Available",
            "ready_replicas": 10,
            "desired_replicas": 10,
            "updated_replicas": 10,
            "conditions": [
                {"type": "Available", "status": "True", "reason": "MinimumReplicasAvailable"},
            ],
            "events": [
                {"type": "Normal", "reason": "ScalingReplicaSet", "message": "Scaled up replica set to 10 (HPA maximum reached)"},
            ],
            "resource_limits": {"cpu": "2000m", "memory": "2048Mi"},
            "resource_requests": {"cpu": "500m", "memory": "512Mi"},
            "image": "checkout-service:v3.1.0",
            "revision": 5,
            "previous_revision": 4,
        },
        "HPA": {
            "status": "ScalingLimited",
            "current_replicas": 10,
            "desired_replicas": 14,
            "min_replicas": 2,
            "max_replicas": 10,
            "conditions": [
                {"type": "ScalingLimited", "status": "True", "reason": "TooManyReplicas", "message": "the desired replica count is more than the maximum replica count"},
                {"type": "AbleToScale", "status": "False", "reason": "ScaleUpLimited"},
            ],
            "metrics": {
                "cpu_utilization_percent": 94,
                "memory_utilization_percent": 85,
            },
            "events": [
                {"type": "Warning", "reason": "FailedScale", "message": "New size 14 exceeds maximum size 10"},
            ],
        },
    },
    "inventory-service": {
        "Deployment": {
            "status": "Available",
            "ready_replicas": 2,
            "desired_replicas": 2,
            "updated_replicas": 2,
            "conditions": [
                {"type": "Available", "status": "True", "reason": "MinimumReplicasAvailable"},
                {"type": "Progressing", "status": "True", "reason": "NewReplicaSetAvailable"},
            ],
            "events": [],
            "resource_limits": {"cpu": "500m", "memory": "512Mi"},
            "resource_requests": {"cpu": "100m", "memory": "128Mi"},
            "image": "inventory-service:v1.2.3",
            "revision": 3,
            "previous_revision": 2,
        }
    },
}


def describe_k8s_resource(resource_type: str, name: str, namespace: str) -> dict:
    """
    Get detailed Kubernetes resource status, conditions, and events.
    """
    try:
        if not config.mock_mode:
            return _describe_k8s_resource_real(resource_type, name, namespace)

        # Find mock data
        resource_data = None
        for service_key, resources in MOCK_K8S_RESOURCES.items():
            if service_key in name.lower() or name.lower() in service_key:
                if resource_type in resources:
                    resource_data = resources[resource_type].copy()
                    break

        if resource_data is None:
            resource_data = {
                "status": "Available",
                "ready_replicas": 2,
                "desired_replicas": 2,
                "conditions": [{"type": "Available", "status": "True", "reason": "MinimumReplicasAvailable"}],
                "events": [],
                "resource_limits": {"cpu": "500m", "memory": "512Mi"},
                "resource_requests": {"cpu": "100m", "memory": "128Mi"},
            }

        return {
            "resource_type": resource_type,
            "name": name,
            "namespace": namespace,
            "timestamp": datetime.utcnow().isoformat(),
            "data": resource_data,
            "source": "k8s_mock",
        }
    except Exception as e:
        return {"error": str(e), "resource_type": resource_type, "name": name, "namespace": namespace}


def _describe_k8s_resource_real(resource_type: str, name: str, namespace: str) -> dict:
    """Real Kubernetes client implementation."""
    try:
        from kubernetes import client, config as k8s_config
        k8s_config.load_kube_config(config_file=config.k8s_kubeconfig_path)
        apps_v1 = client.AppsV1Api()
        core_v1 = client.CoreV1Api()

        if resource_type == "Deployment":
            dep = apps_v1.read_namespaced_deployment(name=name, namespace=namespace)
            return {
                "resource_type": resource_type,
                "name": name,
                "namespace": namespace,
                "timestamp": datetime.utcnow().isoformat(),
                "data": {
                    "status": dep.status.conditions[-1].type if dep.status.conditions else "Unknown",
                    "ready_replicas": dep.status.ready_replicas or 0,
                    "desired_replicas": dep.spec.replicas or 0,
                    "conditions": [
                        {"type": c.type, "status": c.status, "reason": c.reason}
                        for c in (dep.status.conditions or [])
                    ],
                },
                "source": "k8s_real",
            }
        return {"error": f"Resource type {resource_type} not yet supported in real mode"}
    except Exception as e:
        return {"error": f"Kubernetes API error: {str(e)}"}


def restart_k8s_pod(pod_name: str, namespace: str, confirmed: bool) -> dict:
    """
    Restart a Kubernetes pod. Safety gate: confirmed must be True.
    """
    if not confirmed:
        return {
            "success": False,
            "message": "Safety gate: confirmed=False. Set confirmed=True to execute pod restart.",
            "pod_name": pod_name,
            "namespace": namespace,
        }

    try:
        if not config.mock_mode:
            return _restart_pod_real(pod_name, namespace)

        return {
            "success": True,
            "message": f"Pod {pod_name} in namespace {namespace} has been deleted and will be recreated by the ReplicaSet controller.",
            "pod_name": pod_name,
            "namespace": namespace,
            "timestamp": datetime.utcnow().isoformat(),
            "expected_ready_in_seconds": 30,
            "source": "k8s_mock",
        }
    except Exception as e:
        return {"success": False, "error": str(e), "pod_name": pod_name, "namespace": namespace}


def _restart_pod_real(pod_name: str, namespace: str) -> dict:
    try:
        from kubernetes import client, config as k8s_config
        k8s_config.load_kube_config(config_file=config.k8s_kubeconfig_path)
        core_v1 = client.CoreV1Api()
        core_v1.delete_namespaced_pod(name=pod_name, namespace=namespace)
        return {
            "success": True,
            "message": f"Pod {pod_name} deleted. Will be recreated by controller.",
            "pod_name": pod_name,
            "namespace": namespace,
            "timestamp": datetime.utcnow().isoformat(),
            "source": "k8s_real",
        }
    except Exception as e:
        return {"success": False, "error": f"Kubernetes API error: {str(e)}"}


def scale_k8s_deployment(
    deployment_name: str, namespace: str, replicas: int, reason: str = ""
) -> dict:
    """
    Scale a Kubernetes deployment. Safety gate: replicas must be 1-20.
    """
    if not (1 <= replicas <= 20):
        return {
            "success": False,
            "message": f"Safety gate: replicas={replicas} is outside allowed range 1-20.",
            "deployment_name": deployment_name,
        }

    try:
        if not config.mock_mode:
            return _scale_deployment_real(deployment_name, namespace, replicas)

        # Determine previous replicas from mock data
        previous_replicas = 3
        for service_key, resources in MOCK_K8S_RESOURCES.items():
            if service_key in deployment_name.lower():
                dep = resources.get("Deployment", {})
                previous_replicas = dep.get("ready_replicas", 3)
                break

        return {
            "success": True,
            "deployment_name": deployment_name,
            "namespace": namespace,
            "previous_replicas": previous_replicas,
            "new_replicas": replicas,
            "reason": reason,
            "status": "ScalingInProgress",
            "timestamp": datetime.utcnow().isoformat(),
            "expected_ready_in_seconds": 60,
            "source": "k8s_mock",
        }
    except Exception as e:
        return {"success": False, "error": str(e), "deployment_name": deployment_name}


def _scale_deployment_real(deployment_name: str, namespace: str, replicas: int) -> dict:
    try:
        from kubernetes import client, config as k8s_config
        k8s_config.load_kube_config(config_file=config.k8s_kubeconfig_path)
        apps_v1 = client.AppsV1Api()
        dep = apps_v1.read_namespaced_deployment(name=deployment_name, namespace=namespace)
        previous = dep.spec.replicas
        dep.spec.replicas = replicas
        apps_v1.patch_namespaced_deployment(name=deployment_name, namespace=namespace, body=dep)
        return {
            "success": True,
            "deployment_name": deployment_name,
            "namespace": namespace,
            "previous_replicas": previous,
            "new_replicas": replicas,
            "status": "ScalingInProgress",
            "timestamp": datetime.utcnow().isoformat(),
            "source": "k8s_real",
        }
    except Exception as e:
        return {"success": False, "error": f"Kubernetes API error: {str(e)}"}


def rollback_deployment(deployment_name: str, namespace: str, confirmed: bool) -> dict:
    """
    Roll back a deployment to the previous revision. Safety gate: confirmed must be True.
    """
    if not confirmed:
        return {
            "success": False,
            "message": "Safety gate: confirmed=False. Set confirmed=True to execute rollback.",
            "deployment_name": deployment_name,
            "namespace": namespace,
        }

    try:
        # Find revision info from mock data
        rolled_back_to = 11
        for service_key, resources in MOCK_K8S_RESOURCES.items():
            if service_key in deployment_name.lower():
                dep = resources.get("Deployment", {})
                rolled_back_to = dep.get("previous_revision", rolled_back_to)
                break

        return {
            "success": True,
            "deployment_name": deployment_name,
            "namespace": namespace,
            "rolled_back_to_revision": rolled_back_to,
            "status": "RolloutInProgress",
            "message": f"Successfully triggered rollback of {deployment_name} to revision {rolled_back_to}",
            "timestamp": datetime.utcnow().isoformat(),
            "expected_ready_in_seconds": 90,
            "source": "k8s_mock",
        }
    except Exception as e:
        return {"success": False, "error": str(e), "deployment_name": deployment_name}
