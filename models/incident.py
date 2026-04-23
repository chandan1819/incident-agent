from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
from enum import Enum
import uuid


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ActionTaken(str, Enum):
    NONE = "none"
    POD_RESTARTED = "pod_restarted"
    SCALED_UP = "scaled_up"
    ROLLED_BACK = "rolled_back"
    ALERT_SENT = "alert_sent"
    SUGGESTED_ONLY = "suggested_only"


class IncidentReport(BaseModel):
    incident_id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8].upper())
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    incident_summary: str
    detected_issue: str
    root_cause: str
    confidence: int = Field(ge=0, le=100)
    severity: Severity
    recommended_action: str
    action_taken: ActionTaken
    logs_analysis: str
    metrics_analysis: str
    next_steps: str
    tools_called: list[str] = Field(default_factory=list)
    duration_seconds: float = 0.0

    def to_display_dict(self) -> dict:
        return {
            "Incident ID": self.incident_id,
            "Timestamp": self.timestamp.isoformat(),
            "Summary": self.incident_summary,
            "Detected Issue": self.detected_issue,
            "Root Cause": self.root_cause,
            "Confidence": f"{self.confidence}%",
            "Severity": self.severity.value.upper(),
            "Recommended Action": self.recommended_action,
            "Action Taken": self.action_taken.value,
            "Logs Analysis": self.logs_analysis,
            "Metrics Analysis": self.metrics_analysis,
            "Next Steps": self.next_steps,
            "Tools Called": ", ".join(self.tools_called),
            "Duration": f"{self.duration_seconds:.2f}s",
        }
