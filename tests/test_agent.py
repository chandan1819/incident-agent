"""
Tests for the DevOps Incident Management Agent.

Run with: pytest tests/ -v
Note: Tests that call the real Anthropic API require ANTHROPIC_API_KEY to be set.
"""
import json
import pytest
import re
from unittest.mock import MagicMock, patch
from datetime import datetime

from models.incident import IncidentReport, Severity, ActionTaken
from agent import SafetyGate, IncidentAgent
from schemas.tool_schemas import ALL_TOOL_SCHEMAS, TOOL_NAMES
from tools.metrics_tools import get_metrics
from tools.logs_tools import get_logs
from tools.k8s_tools import describe_k8s_resource, restart_k8s_pod, scale_k8s_deployment, rollback_deployment
from tools.aws_tools import check_aws_health
from tools.comms_tools import send_slack_message


# ─── Tool Unit Tests ──────────────────────────────────────────────────────────

class TestMetricsTools:
    def test_get_metrics_payment_service_high_latency(self):
        result = get_metrics("payment-service", "5m")
        assert "metrics" in result
        assert result["metrics"]["latency_p99_ms"] > 2000
        assert result["metrics"]["error_rate_percent"] > 5
        assert result["status"] == "degraded"

    def test_get_metrics_inventory_service_healthy(self):
        result = get_metrics("inventory-service", "5m")
        assert result["metrics"]["error_rate_percent"] < 1.0
        assert result["metrics"]["latency_p99_ms"] < 200
        assert result["status"] == "healthy"

    def test_get_metrics_returns_required_fields(self):
        result = get_metrics("some-service", "15m")
        assert "service_name" in result
        assert "metrics" in result
        metrics = result["metrics"]
        for field in ["cpu_percent", "memory_mb", "latency_p50_ms", "latency_p99_ms", "error_rate_percent", "rps"]:
            assert field in metrics


class TestLogsTools:
    def test_get_logs_auth_service_oom(self):
        result = get_logs("auth-service", "5m")
        assert "OOM_KILLED" in result["detected_patterns"]
        assert "CRASH_LOOP_BACKOFF" in result["detected_patterns"]
        assert result["severity"] == "critical"

    def test_get_logs_inventory_service_clean(self):
        result = get_logs("inventory-service", "5m")
        assert result["detected_patterns"] == []
        assert result["severity"] == "none"

    def test_get_logs_returns_required_fields(self):
        result = get_logs("payment-service", "15m", level="ERROR")
        assert "log_lines" in result
        assert "detected_patterns" in result
        assert "severity" in result
        assert isinstance(result["log_lines"], list)


class TestK8sTools:
    def test_describe_deployment_payment_service(self):
        result = describe_k8s_resource("Deployment", "payment-service", "production")
        assert "data" in result
        assert result["resource_type"] == "Deployment"

    def test_restart_pod_blocked_without_confirmation(self):
        result = restart_k8s_pod("auth-service-7f8d9-xkz2p", "production", confirmed=False)
        assert result["success"] is False
        assert "confirmed" in result["message"].lower() or "safety" in result["message"].lower()

    def test_restart_pod_succeeds_with_confirmation(self):
        result = restart_k8s_pod("some-pod-abc", "production", confirmed=True)
        assert result["success"] is True
        assert "timestamp" in result

    def test_scale_deployment_valid_replicas(self):
        result = scale_k8s_deployment("checkout-service", "production", 15)
        assert result["success"] is True
        assert result["new_replicas"] == 15

    def test_scale_deployment_invalid_replicas_too_high(self):
        result = scale_k8s_deployment("checkout-service", "production", 25)
        assert result["success"] is False
        assert "20" in result["message"]

    def test_scale_deployment_invalid_replicas_zero(self):
        result = scale_k8s_deployment("checkout-service", "production", 0)
        assert result["success"] is False

    def test_rollback_blocked_without_confirmation(self):
        result = rollback_deployment("payment-service", "production", confirmed=False)
        assert result["success"] is False

    def test_rollback_succeeds_with_confirmation(self):
        result = rollback_deployment("payment-service", "production", confirmed=True)
        assert result["success"] is True
        assert "rolled_back_to_revision" in result


class TestAWSTools:
    def test_check_rds_health_returns_events(self):
        result = check_aws_health("RDS")
        assert "status" in result
        assert "recent_events" in result
        assert result["status"] == "DEGRADED"

    def test_check_eks_health_healthy(self):
        result = check_aws_health("EKS")
        assert result["status"] == "HEALTHY"

    def test_check_all_services(self):
        result = check_aws_health("ALL")
        assert "services" in result
        assert "degraded_services" in result
        assert "RDS" in result["services"]


class TestCommsTools:
    def test_send_slack_mock_mode(self):
        result = send_slack_message("#incidents", "Test alert message", "critical")
        assert result["sent"] is True
        assert result["channel"] == "#incidents"
        assert result["severity"] == "critical"


# ─── Safety Gate Tests ────────────────────────────────────────────────────────

class TestSafetyGate:
    def test_non_destructive_tool_always_allowed(self):
        gate = SafetyGate(auto_remediate=False, confidence_threshold=85)
        allowed, reason = gate.check("get_metrics", {}, confidence=0)
        assert allowed is True

    def test_destructive_tool_blocked_when_auto_remediate_false(self):
        gate = SafetyGate(auto_remediate=False, confidence_threshold=85)
        allowed, reason = gate.check("restart_k8s_pod", {"confirmed": True}, confidence=95)
        assert allowed is False
        assert "AUTO_REMEDIATE" in reason

    def test_destructive_tool_blocked_low_confidence(self):
        gate = SafetyGate(auto_remediate=True, confidence_threshold=85)
        allowed, reason = gate.check("restart_k8s_pod", {"confirmed": True}, confidence=70)
        assert allowed is False
        assert "70%" in reason

    def test_destructive_tool_allowed_high_confidence_auto_remediate(self):
        gate = SafetyGate(auto_remediate=True, confidence_threshold=85)
        allowed, reason = gate.check("restart_k8s_pod", {"confirmed": True}, confidence=90)
        assert allowed is True

    def test_scale_blocked_out_of_range(self):
        gate = SafetyGate(auto_remediate=True, confidence_threshold=85)
        allowed, reason = gate.check("scale_k8s_deployment", {"replicas": 25}, confidence=95)
        assert allowed is False
        assert "20" in reason

    def test_rollback_blocked_without_confirmed_flag(self):
        gate = SafetyGate(auto_remediate=True, confidence_threshold=85)
        allowed, reason = gate.check("rollback_deployment", {"confirmed": False}, confidence=95)
        assert allowed is False


# ─── Tool Schema Tests ────────────────────────────────────────────────────────

class TestToolSchemas:
    def test_all_schemas_have_required_fields(self):
        for schema in ALL_TOOL_SCHEMAS:
            assert "name" in schema, f"Schema missing 'name': {schema}"
            assert "description" in schema, f"Schema {schema['name']} missing 'description'"
            assert "input_schema" in schema, f"Schema {schema['name']} missing 'input_schema'"
            assert schema["input_schema"]["type"] == "object"
            assert "properties" in schema["input_schema"]

    def test_all_expected_tools_present(self):
        expected = {
            "get_metrics",
            "get_logs",
            "describe_k8s_resource",
            "restart_k8s_pod",
            "scale_k8s_deployment",
            "rollback_deployment",
            "check_aws_health",
            "send_slack_message",
        }
        assert expected == TOOL_NAMES

    def test_schemas_are_anthropic_format(self):
        for schema in ALL_TOOL_SCHEMAS:
            # Anthropic tool use format check
            assert isinstance(schema["name"], str)
            assert isinstance(schema["description"], str)
            assert isinstance(schema["input_schema"], dict)
            input_schema = schema["input_schema"]
            assert "properties" in input_schema
            if "required" in input_schema:
                assert isinstance(input_schema["required"], list)


# ─── Incident Report Parsing Tests ───────────────────────────────────────────

class TestIncidentReportParsing:
    def test_extract_json_from_markdown_fences(self):
        from agent import IncidentAgent
        agent = IncidentAgent.__new__(IncidentAgent)

        text = """
        Based on my analysis:

        ```json
        {
          "incident_summary": "Payment service latency spike",
          "detected_issue": "DB connection pool exhaustion",
          "root_cause": "RDS max connections reached",
          "confidence": "87",
          "recommended_action": "Restart pods and increase connection pool",
          "action_taken": "none",
          "logs_analysis": "Found DB_CONNECTION_POOL_EXHAUSTION pattern",
          "metrics_analysis": "P99 latency 2847ms, error rate 8.3%",
          "next_steps": "1. Monitor RDS connections 2. Update connection pool config"
        }
        ```
        """
        result = agent._extract_json_from_response(text)
        assert result is not None
        assert result["incident_summary"] == "Payment service latency spike"
        assert result["confidence"] == "87"

    def test_build_incident_report_from_json(self):
        from agent import IncidentAgent
        agent = IncidentAgent.__new__(IncidentAgent)

        raw = {
            "incident_summary": "Auth service OOM",
            "detected_issue": "Memory leak",
            "root_cause": "Unbounded JWT cache",
            "confidence": "91",
            "recommended_action": "Restart pods and patch cache eviction",
            "action_taken": "pod_restarted",
            "logs_analysis": "OOMKilled detected 7 times",
            "metrics_analysis": "Memory at 98% of limit",
            "next_steps": "Deploy hotfix for cache eviction",
        }
        report = agent._build_incident_report(raw, ["get_metrics", "get_logs", "restart_k8s_pod"], 12.5)
        assert isinstance(report, IncidentReport)
        assert report.confidence == 91
        assert report.action_taken == ActionTaken.POD_RESTARTED
        assert len(report.tools_called) == 3
        assert report.duration_seconds == 12.5

    def test_pydantic_model_validation(self):
        report = IncidentReport(
            incident_summary="Test",
            detected_issue="Test issue",
            root_cause="Test root cause",
            confidence=75,
            severity=Severity.HIGH,
            recommended_action="Do something",
            action_taken=ActionTaken.SUGGESTED_ONLY,
            logs_analysis="Some logs",
            metrics_analysis="Some metrics",
            next_steps="Some steps",
        )
        assert report.confidence == 75
        assert report.severity == Severity.HIGH

    def test_pydantic_confidence_bounds(self):
        with pytest.raises(Exception):
            IncidentReport(
                incident_summary="Test",
                detected_issue="Test",
                root_cause="Test",
                confidence=150,  # Invalid
                severity=Severity.LOW,
                recommended_action="Test",
                action_taken=ActionTaken.NONE,
                logs_analysis="",
                metrics_analysis="",
                next_steps="",
            )


# ─── Integration Tests (require ANTHROPIC_API_KEY) ───────────────────────────

@pytest.mark.integration
class TestAgentIntegration:
    """Integration tests that call the real Anthropic API. Mark with --integration to run."""

    @pytest.fixture
    def agent(self):
        return IncidentAgent()

    def test_agent_inventory_false_alarm(self, agent):
        """Inventory service should be diagnosed as a false alarm — action_taken should be none."""
        alert = (
            "ALERT: Anomaly detection triggered on inventory-service. "
            "Service: inventory-service. Namespace: production. Investigate."
        )
        report = agent.run(alert)
        assert isinstance(report, IncidentReport)
        assert report.action_taken in (ActionTaken.NONE, ActionTaken.SUGGESTED_ONLY)
        assert report.confidence >= 0

    def test_agent_payment_scenario(self, agent):
        """Payment service with high latency should suggest scaling or rollback."""
        alert = (
            "ALERT: payment-service P99 latency 2847ms (SLA: 500ms). "
            "Error rate: 8.3%. Namespace: production."
        )
        report = agent.run(alert)
        assert isinstance(report, IncidentReport)
        assert report.confidence > 0
        assert len(report.tools_called) >= 2  # Should call at least get_metrics and get_logs

    def test_agent_safety_gate_blocks_remediation(self):
        """With auto_remediate=False, destructive tools should be blocked."""
        import config as cfg
        original = cfg.config.auto_remediate
        cfg.config.auto_remediate = False

        try:
            agent = IncidentAgent()
            gate = agent.safety_gate
            allowed, reason = gate.check("restart_k8s_pod", {"confirmed": True}, confidence=99)
            assert allowed is False
        finally:
            cfg.config.auto_remediate = original
