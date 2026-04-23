"""
Core ReAct agent loop for the DevOps Incident Management agent.
"""
import json
import re
import time
import logging
import os
from datetime import datetime
from typing import Any, Callable, Optional

import anthropic

from config import config
from models.incident import IncidentReport, Severity, ActionTaken
from schemas.tool_schemas import ALL_TOOL_SCHEMAS
from prompts.system_prompt import SYSTEM_PROMPT
from tools import TOOL_REGISTRY

logger = logging.getLogger(__name__)


class SafetyGate:
    """Controls whether destructive Kubernetes operations are allowed."""

    DESTRUCTIVE_TOOLS = {"restart_k8s_pod", "rollback_deployment", "scale_k8s_deployment"}

    def __init__(self, auto_remediate: bool, confidence_threshold: int):
        self.auto_remediate = auto_remediate
        self.confidence_threshold = confidence_threshold
        self._current_confidence: int = 0

    def set_confidence(self, confidence: int) -> None:
        self._current_confidence = confidence

    def check(
        self, tool_name: str, tool_input: dict, confidence: int
    ) -> tuple[bool, str]:
        """
        Returns (allowed: bool, reason: str).
        """
        if tool_name not in self.DESTRUCTIVE_TOOLS:
            return True, "Non-destructive tool — allowed."

        if not self.auto_remediate:
            return (
                False,
                f"AUTO_REMEDIATE=False: destructive tool '{tool_name}' blocked. "
                "Enable auto_remediate in config or environment to allow autonomous remediation.",
            )

        if confidence < self.confidence_threshold:
            return (
                False,
                f"Confidence {confidence}% < threshold {self.confidence_threshold}%: "
                f"blocking '{tool_name}'. Increase confidence before executing.",
            )

        # Scale-specific guard
        if tool_name == "scale_k8s_deployment":
            replicas = tool_input.get("replicas", 0)
            if not (1 <= replicas <= 20):
                return (
                    False,
                    f"Safety gate: replicas={replicas} outside allowed range [1, 20].",
                )

        # Confirmation guard for restart and rollback
        if tool_name in ("restart_k8s_pod", "rollback_deployment"):
            if not tool_input.get("confirmed", False):
                return (
                    False,
                    f"Safety gate: '{tool_name}' requires confirmed=True in tool input.",
                )

        logger.info(
            "SafetyGate ALLOWED: tool=%s confidence=%d%% auto_remediate=%s",
            tool_name,
            confidence,
            self.auto_remediate,
        )
        return True, f"Safety check passed: confidence={confidence}%, auto_remediate={self.auto_remediate}"


class IncidentAgent:
    """
    ReAct-pattern agent for autonomous DevOps incident management.
    """

    def __init__(self, status_callback: Optional[Callable[[str, str, dict], None]] = None):
        self.client = anthropic.Anthropic(api_key=config.anthropic_api_key)
        self.safety_gate = SafetyGate(
            auto_remediate=config.auto_remediate,
            confidence_threshold=config.confidence_threshold,
        )
        self.status_callback = status_callback or (lambda *a: None)
        self._ensure_log_dir()

    def _ensure_log_dir(self) -> None:
        os.makedirs(config.log_dir, exist_ok=True)

    def _log_to_jsonl(self, record: dict) -> None:
        today = datetime.utcnow().strftime("%Y%m%d")
        path = os.path.join(config.log_dir, f"incidents_{today}.jsonl")
        with open(path, "a") as f:
            f.write(json.dumps(record) + "\n")

    def _execute_tool(self, tool_name: str, tool_input: dict, confidence: int = 0) -> dict:
        """Execute a tool with safety gate checks."""
        allowed, reason = self.safety_gate.check(tool_name, tool_input, confidence)

        tool_call_record = {
            "timestamp": datetime.utcnow().isoformat(),
            "tool_name": tool_name,
            "tool_input": tool_input,
            "safety_allowed": allowed,
            "safety_reason": reason,
        }

        if not allowed:
            result = {
                "blocked": True,
                "reason": reason,
                "tool_name": tool_name,
            }
            tool_call_record["result"] = result
            self._log_to_jsonl({"type": "tool_blocked", **tool_call_record})
            logger.warning("Tool blocked by SafetyGate: %s — %s", tool_name, reason)
            return result

        tool_fn = TOOL_REGISTRY.get(tool_name)
        if tool_fn is None:
            result = {"error": f"Unknown tool: {tool_name}"}
            self._log_to_jsonl({"type": "tool_error", **tool_call_record, "result": result})
            return result

        try:
            result = tool_fn(**tool_input)
        except Exception as e:
            result = {"error": str(e), "tool_name": tool_name}

        tool_call_record["result"] = result
        self._log_to_jsonl({"type": "tool_call", **tool_call_record})
        return result

    def _extract_json_from_response(self, text: str) -> Optional[dict]:
        """Robustly extract JSON block from Claude's response."""
        # Try ```json ... ``` blocks first
        pattern = r"```(?:json)?\s*(\{.*?\})\s*```"
        matches = re.findall(pattern, text, re.DOTALL)
        for match in matches:
            try:
                return json.loads(match)
            except json.JSONDecodeError:
                continue

        # Try bare JSON object
        try:
            start = text.index("{")
            end = text.rindex("}") + 1
            return json.loads(text[start:end])
        except (ValueError, json.JSONDecodeError):
            pass

        return None

    def _build_incident_report(
        self,
        raw_json: dict,
        tools_called: list[str],
        duration_seconds: float,
    ) -> IncidentReport:
        """Convert Claude's JSON output into a typed IncidentReport."""
        confidence_raw = raw_json.get("confidence", "0")
        if isinstance(confidence_raw, str):
            confidence_raw = confidence_raw.replace("%", "").strip()
        confidence = max(0, min(100, int(float(confidence_raw))))

        action_str = raw_json.get("action_taken", "none").strip().lower()
        try:
            action_taken = ActionTaken(action_str)
        except ValueError:
            action_taken = ActionTaken.NONE

        # Infer severity from confidence and action
        if confidence >= 85:
            severity = Severity.CRITICAL if action_taken != ActionTaken.NONE else Severity.HIGH
        elif confidence >= 60:
            severity = Severity.HIGH
        elif confidence >= 40:
            severity = Severity.MEDIUM
        else:
            severity = Severity.LOW

        return IncidentReport(
            incident_summary=raw_json.get("incident_summary", "Incident investigated"),
            detected_issue=raw_json.get("detected_issue", "Unknown"),
            root_cause=raw_json.get("root_cause", "Unknown"),
            confidence=confidence,
            severity=severity,
            recommended_action=raw_json.get("recommended_action", "Manual investigation required"),
            action_taken=action_taken,
            logs_analysis=raw_json.get("logs_analysis", ""),
            metrics_analysis=raw_json.get("metrics_analysis", ""),
            next_steps=raw_json.get("next_steps", ""),
            tools_called=tools_called,
            duration_seconds=duration_seconds,
        )

    def run(self, alert: str) -> IncidentReport:
        """
        Run the ReAct agent loop for an incident alert.
        Returns a structured IncidentReport.
        """
        start_time = time.time()
        conversation_history: list[dict] = [{"role": "user", "content": alert}]
        tools_called: list[str] = []
        iterations = 0
        current_confidence = 0

        self._log_to_jsonl({
            "type": "incident_start",
            "timestamp": datetime.utcnow().isoformat(),
            "alert": alert,
        })

        while iterations < config.max_agent_iterations:
            iterations += 1
            logger.info("Agent iteration %d/%d", iterations, config.max_agent_iterations)

            response = self.client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=4096,
                system=SYSTEM_PROMPT,
                tools=ALL_TOOL_SCHEMAS,
                messages=conversation_history,
            )

            # Add assistant response to history
            conversation_history.append({
                "role": "assistant",
                "content": response.content,
            })

            if response.stop_reason == "end_turn":
                # Extract final text and parse JSON
                final_text = ""
                for block in response.content:
                    if hasattr(block, "text"):
                        final_text += block.text

                raw_json = self._extract_json_from_response(final_text)
                duration = time.time() - start_time

                if raw_json:
                    report = self._build_incident_report(raw_json, tools_called, duration)
                else:
                    # Fallback report if JSON extraction fails
                    report = IncidentReport(
                        incident_summary="Investigation completed — JSON extraction failed",
                        detected_issue="Unknown — see raw response",
                        root_cause="Could not parse structured output from agent",
                        confidence=0,
                        severity=Severity.LOW,
                        recommended_action="Manual investigation required",
                        action_taken=ActionTaken.NONE,
                        logs_analysis="",
                        metrics_analysis="",
                        next_steps="Check logs for raw agent output",
                        tools_called=tools_called,
                        duration_seconds=duration,
                    )

                self._log_to_jsonl({
                    "type": "incident_complete",
                    "timestamp": datetime.utcnow().isoformat(),
                    "incident_id": report.incident_id,
                    "alert": alert,
                    "duration_seconds": duration,
                    "tools_called": tools_called,
                    "confidence": report.confidence,
                    "action_taken": report.action_taken.value,
                })
                return report

            elif response.stop_reason == "tool_use":
                tool_results = []

                for block in response.content:
                    if block.type != "tool_use":
                        continue

                    tool_name = block.name
                    tool_input = block.input
                    tool_use_id = block.id

                    tools_called.append(tool_name)
                    self.status_callback("tool_call", tool_name, tool_input)
                    logger.info("Executing tool: %s(%s)", tool_name, tool_input)

                    result = self._execute_tool(tool_name, tool_input, current_confidence)

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": tool_use_id,
                        "content": json.dumps(result),
                    })

                # Add tool results to conversation
                conversation_history.append({
                    "role": "user",
                    "content": tool_results,
                })

            else:
                # Unexpected stop reason
                logger.warning("Unexpected stop_reason: %s", response.stop_reason)
                break

        # Max iterations reached — build a fallback report
        duration = time.time() - start_time
        return IncidentReport(
            incident_summary="Agent reached maximum iterations without conclusion",
            detected_issue="Investigation incomplete",
            root_cause="Max iterations exceeded",
            confidence=0,
            severity=Severity.MEDIUM,
            recommended_action="Manual investigation required",
            action_taken=ActionTaken.NONE,
            logs_analysis="",
            metrics_analysis="",
            next_steps="Increase max_agent_iterations or investigate manually",
            tools_called=tools_called,
            duration_seconds=duration,
        )
