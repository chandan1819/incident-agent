# DevOps Incident Management Agent

An autonomous SRE AI agent that investigates and remediates Kubernetes + AWS production incidents using the Anthropic Claude API with tool_use (function calling).

## Architecture

```
                    ┌─────────────────────────────────────────────┐
                    │            Incident Alert (CLI)              │
                    └────────────────────┬────────────────────────┘
                                         │
                    ┌────────────────────▼────────────────────────┐
                    │             ReAct Agent Loop                 │
                    │  ┌────────────────────────────────────────┐ │
                    │  │  1. Send alert + system prompt          │ │
                    │  │  2. Claude reasons → returns tool calls │ │
                    │  │  3. SafetyGate checks each tool call    │ │
                    │  │  4. Execute approved tools              │ │
                    │  │  5. Feed results back to Claude         │ │
                    │  │  6. Repeat until end_turn               │ │
                    │  └────────────────────────────────────────┘ │
                    └────────────────────┬────────────────────────┘
                                         │
              ┌──────────────────────────┼──────────────────────────┐
              │                          │                           │
   ┌──────────▼─────────┐    ┌──────────▼──────────┐   ┌──────────▼──────────┐
   │  Kubernetes Tools  │    │    AWS Tools         │   │   Comms Tools       │
   │  ─────────────     │    │  ──────────          │   │  ────────────       │
   │  describe_resource │    │  check_aws_health    │   │  send_slack_message │
   │  restart_pod       │    │  (RDS, EKS, ALB...)  │   └─────────────────────┘
   │  scale_deployment  │    └─────────────────────┘
   │  rollback          │
   └────────────────────┘
              │
   ┌──────────▼─────────────────────────────────────────────────────────────┐
   │  Observability Tools                                                    │
   │  get_metrics (Prometheus) | get_logs (kubectl logs)                    │
   └─────────────────────────────────────────────────────────────────────────┘
              │
   ┌──────────▼──────────┐
   │   SafetyGate        │
   │  ─────────────      │
   │  confidence check   │
   │  auto_remediate     │
   │  replica bounds     │
   │  confirmation flags │
   └─────────────────────┘
              │
   ┌──────────▼──────────┐
   │  IncidentReport     │
   │  (Pydantic Model)   │
   │  + JSONL audit log  │
   └─────────────────────┘
```

## Setup

### 1. Clone and install

```bash
cd incident-agent
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env and add your ANTHROPIC_API_KEY
```

### 3. Run

```bash
# Predefined scenarios (no real K8s/AWS needed)
python main.py --scenario payment
python main.py --scenario auth
python main.py --scenario gateway
python main.py --scenario inventory
python main.py --scenario checkout

# Custom alert
python main.py --alert "High latency in payment-service > 2s for last 5 minutes"

# Interactive mode
python main.py --interactive

# JSON output
python main.py --scenario auth --json
```

## Example Scenarios and Expected Outputs

### 1. payment-service (DB connection pool exhaustion)
```
Alert: P99 latency 2847ms (SLA: 500ms), error rate 8.3%
Expected: Agent calls get_metrics → get_logs → check_aws_health(RDS)
          Detects: DB_CONNECTION_POOL_EXHAUSTION + RDS max connections
          Confidence: ~88%
          Action: Suggests pod restart + RDS connection limit increase
```

### 2. auth-service (CrashLoopBackOff + OOMKilled)
```
Alert: CrashLoopBackOff, 7 restarts, OOMKilled
Expected: Agent calls get_metrics → get_logs → describe_k8s_resource(Pod)
          Detects: Memory leak in JWT cache
          Confidence: ~92%
          Action: Restart pod + recommend memory limit increase
```

### 3. api-gateway (5xx spike from upstream failure)
```
Alert: 15.2% error rate (threshold: 5%)
Expected: Agent calls get_metrics → get_logs → check_aws_health
          Detects: Upstream service failures (payment-service + inventory-service)
          Confidence: ~80%
          Action: Suggests manual investigation of upstream dependencies
```

### 4. inventory-service (false alarm)
```
Alert: Anomaly detection triggered
Expected: Agent calls get_metrics → get_logs
          Detects: All metrics healthy, no patterns in logs
          Confidence: ~95% (this is a false alarm)
          Action: none — closes the incident
```

### 5. checkout-service (HPA maxed, needs scale-up)
```
Alert: HPA at 10/10 replicas, CPU 94.8%
Expected: Agent calls get_metrics → get_logs → describe_k8s_resource(HPA)
          Detects: HPA_MAX_REPLICAS + CPU_THROTTLING
          Confidence: ~90%
          Action: scale_k8s_deployment to 15 replicas (if auto_remediate=true)
```

## Configuration

| Variable | Default | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | Required. Your Anthropic API key |
| `MOCK_MODE` | `true` | Use mock data instead of real APIs |
| `AUTO_REMEDIATE` | `false` | Allow agent to execute destructive actions |
| `CONFIDENCE_THRESHOLD` | `85` | Minimum confidence % to auto-remediate |
| `MAX_AGENT_ITERATIONS` | `10` | Max tool-call iterations per incident |
| `SLACK_WEBHOOK_URL` | — | Optional Slack webhook for notifications |
| `K8S_KUBECONFIG_PATH` | `~/.kube/config` | Path to kubeconfig |
| `PROMETHEUS_URL` | `http://localhost:9090` | Prometheus base URL |

## Adding New Tools

1. Implement the tool function in `tools/your_tool.py` — must return a `dict`
2. Add the Anthropic JSON schema to `schemas/tool_schemas.py`
3. Add the schema to `ALL_TOOL_SCHEMAS` list
4. Register the function in `tools/__init__.py` → `TOOL_REGISTRY`

That's it — the agent loop picks it up automatically.

## Connecting a Real Kubernetes Cluster

```bash
# In .env:
MOCK_MODE=false
K8S_KUBECONFIG_PATH=/path/to/your/kubeconfig
# Or for in-cluster:
K8S_IN_CLUSTER=true
```

Ensure your kubeconfig has permissions for: `get`, `list`, `watch` on Pods/Deployments, and `delete` on Pods (for restart), `patch` on Deployments (for scaling).

## Connecting Real Prometheus

```bash
# In .env:
MOCK_MODE=false
PROMETHEUS_URL=http://your-prometheus:9090
```

The agent will query Prometheus using the `prometheus-api-client` library. Update `tools/metrics_tools.py` to use `PrometheusConnect` for real queries.

## Running Tests

```bash
# Unit tests (no API key needed)
pytest tests/ -v

# Integration tests (requires ANTHROPIC_API_KEY)
pytest tests/ -v -m integration

# With coverage
pip install pytest-cov
pytest tests/ --cov=. --cov-report=term-missing
```

## Audit Logs

Every incident is logged to `logs/incidents_YYYYMMDD.jsonl`:

```jsonl
{"type": "incident_start", "timestamp": "...", "alert": "..."}
{"type": "tool_call", "tool_name": "get_metrics", "tool_input": {...}, "result": {...}}
{"type": "tool_blocked", "tool_name": "restart_k8s_pod", "safety_reason": "..."}
{"type": "incident_complete", "incident_id": "...", "duration_seconds": 12.4, ...}
```
