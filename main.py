"""
CLI entry point for the DevOps Incident Management Agent.

Usage:
  python main.py --alert "High latency in payment-service > 2s for last 5 minutes"
  python main.py --alert "CrashLoopBackOff detected in auth-service"
  python main.py --interactive
  python main.py --scenario payment
  python main.py --scenario auth
  python main.py --scenario gateway
  python main.py --scenario inventory
  python main.py --scenario checkout
"""
import argparse
import logging
import sys
import json
from datetime import datetime

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.spinner import Spinner
from rich.live import Live
from rich.text import Text
from rich.rule import Rule
from rich import box

from config import config
from agent import IncidentAgent
from models.incident import IncidentReport, Severity

console = Console()

logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

PREDEFINED_SCENARIOS = {
    "payment": (
        "ALERT: payment-service P99 latency exceeded 2000ms threshold for 5 consecutive minutes. "
        "Current P99: 2847ms (SLA: 500ms). Error rate: 8.3%. Service: payment-service. "
        "Namespace: production. Investigate and remediate."
    ),
    "auth": (
        "ALERT: CrashLoopBackOff detected on pod auth-service-7f8d9-xkz2p in namespace production. "
        "Pod has restarted 7 times in the last 30 minutes. Last exit reason: OOMKilled. "
        "Service: auth-service. Investigate root cause and remediate."
    ),
    "gateway": (
        "ALERT: api-gateway 5xx error rate spiked to 15.2% (threshold: 5%). "
        "Affecting all downstream clients. Duration: 8 minutes. "
        "Service: api-gateway. Namespace: production. Urgent investigation required."
    ),
    "inventory": (
        "ALERT: Anomaly detection triggered on inventory-service — unusual traffic pattern detected. "
        "Metrics threshold crossed briefly. Service: inventory-service. Namespace: production. "
        "Please investigate and determine if this is a false alarm."
    ),
    "checkout": (
        "ALERT: checkout-service HPA has been at maximum replicas (10/10) for 15 minutes. "
        "CPU utilization at 94.8%. Request queue depth approaching limit. "
        "Service: checkout-service. Namespace: production. Evaluate scaling options."
    ),
}

SEVERITY_COLORS = {
    Severity.CRITICAL: "bold red",
    Severity.HIGH: "bold orange1",
    Severity.MEDIUM: "bold yellow",
    Severity.LOW: "bold blue",
}

SEVERITY_EMOJIS = {
    Severity.CRITICAL: "🔴",
    Severity.HIGH: "🟠",
    Severity.MEDIUM: "🟡",
    Severity.LOW: "🔵",
}


def print_banner() -> None:
    console.print(
        Panel.fit(
            "[bold cyan]DevOps Incident Management Agent[/bold cyan]\n"
            "[dim]Powered by Claude claude-sonnet-4-20250514 + Anthropic Tool Use[/dim]",
            border_style="cyan",
        )
    )
    console.print()


def print_config_info() -> None:
    mode = "[green]MOCK[/green]" if config.mock_mode else "[red]LIVE[/red]"
    remediate = "[green]ENABLED[/green]" if config.auto_remediate else "[red]DISABLED[/red]"
    console.print(
        f"[dim]Mode:[/dim] {mode}  "
        f"[dim]Auto-Remediate:[/dim] {remediate}  "
        f"[dim]Confidence Threshold:[/dim] [cyan]{config.confidence_threshold}%[/cyan]"
    )
    console.print()


def run_agent_with_display(alert: str) -> IncidentReport:
    """Run the agent with a live spinner and tool call display."""
    tool_log: list[str] = []

    def status_callback(event: str, tool_name: str, tool_input: dict) -> None:
        if event == "tool_call":
            args_str = ", ".join(f"{k}={v!r}" for k, v in tool_input.items())
            msg = f"  [bold cyan]🔧 Calling[/bold cyan] [yellow]{tool_name}[/yellow]({args_str})"
            console.print(msg)
            tool_log.append(f"{tool_name}({args_str})")

    console.print(Panel(f"[bold white]Alert:[/bold white] {alert}", border_style="dim white"))
    console.print()

    agent = IncidentAgent(status_callback=status_callback)

    with console.status("[bold green]Agent investigating...[/bold green]", spinner="dots") as status:
        report = agent.run(alert)

    return report


def print_incident_report(report: IncidentReport) -> None:
    """Print a beautifully formatted incident report."""
    sev_color = SEVERITY_COLORS.get(report.severity, "white")
    sev_emoji = SEVERITY_EMOJIS.get(report.severity, "⚪")

    console.print()
    console.print(Rule(f"[bold]INCIDENT REPORT — {sev_emoji} {report.severity.value.upper()}[/bold]", style=sev_color))
    console.print()

    # Header panel
    header_text = (
        f"[bold]ID:[/bold] {report.incident_id}    "
        f"[bold]Time:[/bold] {report.timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}    "
        f"[bold]Duration:[/bold] {report.duration_seconds:.1f}s"
    )
    console.print(Panel(header_text, border_style=sev_color))

    # Main findings table
    table = Table(box=box.ROUNDED, show_header=False, expand=True, border_style="dim")
    table.add_column("Field", style="bold cyan", width=22)
    table.add_column("Value", style="white")

    table.add_row("Summary", report.incident_summary)
    table.add_row("Detected Issue", report.detected_issue)
    table.add_row("Root Cause", report.root_cause)
    table.add_row(
        "Confidence",
        f"[{'green' if report.confidence >= 85 else 'yellow' if report.confidence >= 60 else 'red'}]{report.confidence}%[/]"
    )
    table.add_row("Severity", f"[{sev_color}]{report.severity.value.upper()}[/]")
    table.add_row("Recommended Action", report.recommended_action)
    table.add_row(
        "Action Taken",
        f"[green]{report.action_taken.value}[/green]"
        if report.action_taken.value != "none"
        else "[dim]none[/dim]",
    )
    table.add_row("", "")
    table.add_row("Metrics Analysis", report.metrics_analysis)
    table.add_row("Logs Analysis", report.logs_analysis)
    table.add_row("Next Steps", report.next_steps)
    table.add_row("", "")
    table.add_row("Tools Called", ", ".join(report.tools_called) if report.tools_called else "[dim]none[/dim]")

    console.print(table)
    console.print()


def interactive_mode() -> None:
    """Run in interactive mode — enter alerts one by one."""
    print_banner()
    print_config_info()
    console.print("[bold]Interactive Mode[/bold] — Type an alert or [dim]'quit'[/dim] to exit.\n")

    while True:
        try:
            alert = console.input("[bold cyan]Alert>[/bold cyan] ").strip()
        except (KeyboardInterrupt, EOFError):
            console.print("\n[dim]Exiting.[/dim]")
            break

        if alert.lower() in ("quit", "exit", "q"):
            break
        if not alert:
            continue

        report = run_agent_with_display(alert)
        print_incident_report(report)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="DevOps Incident Management Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--alert", type=str, help="Alert message to investigate")
    parser.add_argument(
        "--scenario",
        choices=list(PREDEFINED_SCENARIOS.keys()),
        help="Run a predefined incident scenario",
    )
    parser.add_argument("--interactive", action="store_true", help="Run in interactive mode")
    parser.add_argument("--json", action="store_true", help="Output report as JSON")

    args = parser.parse_args()

    if not any([args.alert, args.scenario, args.interactive]):
        parser.print_help()
        sys.exit(1)

    if not config.anthropic_api_key:
        console.print("[bold red]Error:[/bold red] ANTHROPIC_API_KEY not set. Add it to .env or environment.")
        sys.exit(1)

    if args.interactive:
        interactive_mode()
        return

    print_banner()
    print_config_info()

    alert = args.alert or PREDEFINED_SCENARIOS[args.scenario]

    if args.scenario:
        console.print(f"[bold]Running scenario:[/bold] [cyan]{args.scenario}[/cyan]\n")

    report = run_agent_with_display(alert)

    if args.json:
        print(report.model_dump_json(indent=2, default=str))
    else:
        print_incident_report(report)


if __name__ == "__main__":
    main()
