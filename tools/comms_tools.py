"""
Slack notification tool implementation.
"""
import json
import urllib.request
import urllib.error
from datetime import datetime
from config import config


SEVERITY_EMOJIS = {
    "critical": "🔴",
    "high": "🟠",
    "medium": "🟡",
    "low": "🔵",
    "resolved": "🟢",
}


def send_slack_message(channel: str, message: str, severity: str) -> dict:
    """
    Send a formatted Slack notification.
    Uses real webhook if SLACK_WEBHOOK_URL is set, otherwise mocks.
    """
    emoji = SEVERITY_EMOJIS.get(severity.lower(), "⚪")
    timestamp = datetime.utcnow().isoformat()

    formatted_message = (
        f"{emoji} *[{severity.upper()}]* Incident Alert\n"
        f"*Channel:* {channel}\n"
        f"*Time:* {timestamp}\n\n"
        f"{message}"
    )

    if config.slack_webhook_url:
        return _send_real_slack(config.slack_webhook_url, formatted_message, channel, severity, timestamp)

    # Mock mode
    print(f"\n[SLACK MOCK] Would send to {channel}:\n{formatted_message}\n")
    return {
        "sent": True,
        "mock": True,
        "channel": channel,
        "severity": severity,
        "timestamp": timestamp,
        "message_preview": formatted_message[:200],
        "source": "slack_mock",
    }


def _send_real_slack(webhook_url: str, message: str, channel: str, severity: str, timestamp: str) -> dict:
    """Send a real Slack message via webhook."""
    payload = {
        "text": message,
        "channel": channel,
        "username": "IncidentBot",
        "icon_emoji": ":rotating_light:",
    }

    try:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            webhook_url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as response:
            return {
                "sent": True,
                "mock": False,
                "channel": channel,
                "severity": severity,
                "timestamp": timestamp,
                "http_status": response.status,
                "source": "slack_real",
            }
    except urllib.error.URLError as e:
        return {
            "sent": False,
            "error": str(e),
            "channel": channel,
            "severity": severity,
            "timestamp": timestamp,
        }
