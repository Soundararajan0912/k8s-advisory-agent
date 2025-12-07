# Kubernetes Cluster Monitoring & Advisory Agent

Flask-based agent that scans a Kubernetes cluster, aggregates workload & infrastructure data, and uses Azure OpenAI (with Guardrails) to produce a rich Markdown report containing:

- Application errors
- Infrastructure issues
- Foreseeable risks
- Security recommendations
- Scaling recommendations
- Cost optimizations
- Prioritized fix plan

## Features
- Kubernetes API scanning (namespaces, nodes, pods, deployments, events, warnings)
- Optional metrics server integration (metrics.k8s.io) with sampled node & pod usage
- Azure OpenAI GPT-4o for analysis with Guardrails schema validation
- Topic guard restricts prompts to DevOps/K8s subjects
- Markdown report generation with tables
- REST endpoints: `/healthz`, `/scan`, `/report/latest`
- Async job endpoints: `/scan/async`, `/scan/status/<id>`, `/scan/result/<id>`
- Offline scan script: `python scripts/run_scan.py`
- Structured JSON logging (stdout) configurable via `LOG_LEVEL`
- Multi-stage Docker build, non-root runtime, healthcheck
- Helm chart & RBAC manifests

## Environment Variables
| Variable | Description |
|----------|-------------|
| `AZURE_API_KEY` | Azure OpenAI API key |
| `AZURE_API_BASE` | Base endpoint OR full deployment chat completions URL |
| `AZURE_API_VERSION` | API version (default 2024-08-01-preview) |
| `AZURE_DEPLOYMENT` | Deployment name if using short base style |
| `FLASK_ENV` | Flask environment |
| `LOG_LEVEL` | Logging level |

Copy `.env.example` to `.env` and fill values (never commit secrets).

## Run (Non-Docker Mode)

### 1. Create Virtual Environment
Linux/macOS:
```bash
python -m venv .venv
source .venv/bin/activate
```
Windows PowerShell:
```powershell
python -m venv .venv
./.venv/Scripts/Activate.ps1
```

### 2. Install Dependencies
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Set Environment Variables
Linux/macOS:
```bash
export AZURE_API_KEY=YOUR_KEY
export AZURE_API_BASE="https://<endpoint>/openai/deployments/<deployment>/chat/completions"
export AZURE_API_VERSION=2024-08-01-preview
export LOG_LEVEL=INFO
```
Windows PowerShell:
```powershell
$env:AZURE_API_KEY="YOUR_KEY";
$env:AZURE_API_BASE="https://<endpoint>/openai/deployments/<deployment>/chat/completions";
$env:AZURE_API_VERSION="2024-08-01-preview";
$env:LOG_LEVEL="INFO";
```
Optional (if using short base style):
```bash
export AZURE_DEPLOYMENT=gpt-4o
```

### 4. (Optional) Configure Kubernetes Access
Ensure `kubectl get pods` works. Custom kubeconfig:
```powershell
$env:KUBECONFIG="C:\\path\\to\\kubeconfig"
```

### 5. Start the Service
Development:
```bash
python app/main.py
```
Gunicorn:
```bash
python -m gunicorn -w 2 -b 0.0.0.0:8080 app.main:app
```
Visit: http://localhost:8080/healthz

## Trigger a Scan (Synchronous)
```bash
curl -X POST http://localhost:8080/scan
curl http://localhost:8080/report/latest
```

## Async Scan Flow
```bash
JOB=$(curl -s -X POST http://localhost:8080/scan/async | jq -r .job_id)
curl http://localhost:8080/scan/status/$JOB
curl http://localhost:8080/scan/result/$JOB   # when status=completed
```

## Offline Scan
```bash
python scripts/run_scan.py
```
Markdown report saved under `reports/` with timestamp.

## Docker
```bash
docker build -t k8s-agent:latest .
docker run -p 8080:8080 --env-file .env k8s-agent:latest
```
## Docker Mode

### Build Image
```bash
docker build -t k8s-agent:latest .
```

### Run (Env File)
```bash
docker run -p 8080:8080 --env-file .env k8s-agent:latest
```

### Run (Inline Vars)
```bash
docker run -p 8080:8080 \
  -e AZURE_API_KEY=$AZURE_API_KEY \
  -e AZURE_API_BASE=$AZURE_API_BASE \
  -e AZURE_API_VERSION=2024-08-01-preview \
  k8s-agent:latest
```

### Logs & Exec
```bash
docker logs -f <container_id>
docker exec -it <container_id> sh
```

The Dockerfile includes a HEALTHCHECK hitting `/healthz`.

## Kubernetes Deployment (Example Snippet)
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: k8s-agent
spec:
  replicas: 1
  selector:
    matchLabels:
      app: k8s-agent
  template:
    metadata:
      labels:
        app: k8s-agent
    spec:
      serviceAccountName: k8s-agent
      containers:
        - name: agent
          image: your-repo/k8s-agent:latest
          envFrom:
            - secretRef:
                name: azure-openai-secret
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /healthz
              port: 8080
          livenessProbe:
            httpGet:
              path: /healthz
              port: 8080
```

## Guardrails & Topic Restrictions
The `prompts/report_schema.rail` defines structured output. The `llm/topic_guard.py` blocks unrelated topics to reduce misuse.

## Security Notes
- Avoid sending secrets in raw scan data.
- Consider RBAC read-only ServiceAccount.
- Add network policies to restrict egress only to Azure OpenAI endpoint.

## Metrics Server
If metrics.k8s.io API is available the scanner will sample limited node & pod metrics (first few items) and include markers in raw data (`node_metrics_present`, `pod_metrics_present`). Missing metrics will not fail the scan.

## Helm Install
```bash
helm install k8s-agent charts/k8s-agent \
  --set image.repository=your-repo/k8s-agent \
  --set image.tag=latest \
  --set env.AZURE_API_KEY=$AZURE_API_KEY \
  --set env.AZURE_API_BASE=$AZURE_API_BASE
```
Upgrade:
```bash
helm upgrade k8s-agent charts/k8s-agent --reuse-values
```

## RBAC
Raw manifest: `deploy/rbac.yaml` or use Helm chart with `rbac.create=true` (default).

## Tests
Run unit tests locally:
```bash
pytest -q
```

## Architecture Overview

Component | Purpose
--------- | -------
`scanner/cluster_scanner.py` | Collects cluster & metrics data (graceful fallback if APIs missing)
`llm/azure_client.py` | Azure OpenAI HTTP client wrapper
`prompts/` | System prompt + Guardrails RAIL schema
`analysis/report_builder.py` | Markdown table generation & file persistence
`app/main.py` | Flask API (sync + async job endpoints)
`config/logging_config.py` | Structured JSON logging config
`scripts/run_scan.py` | Offline scanning CLI

## Sample Report Output (Excerpt)
```markdown
# Kubernetes Cluster Report
Generated: 2025-09-22T12:34:56Z

## Summary
Namespaces Scanned: default,kube-system
Workloads: 12  Pods: 47  Nodes: 3

### Application Errors
Component | Issue | Severity | Recommendation
--- | --- | --- | ---
payments-api | CrashLoopBackOff (restarts=5) | high | Inspect image build; verify secrets; add backoff tuning.

### Infrastructure Issues
Component | Issue | Severity | Recommendation
--- | --- | --- | ---
node/ip-10-0-3-21 | MemoryPressure condition present | medium | Reduce pod memory requests or scale node size.

### Scaling Recommendations
Workload | Current | Suggestion | Rationale
--- | --- | --- | ---
checkout-svc | req: 500m/512Mi lim: 1000m/1Gi | Reduce CPU limit to 750m | Sustained usage <40%.

### Cost Optimizations
Resource | Issue | Suggestion | Savings Estimate
--- | --- | --- | ---
payments-api | Over-provisioned memory | Lower request 512Mi -> 256Mi | ~30% node memory freed

### Fix Plan
Priority | Action | Owner | Eta
--- | --- | --- | ---
P1 | Resolve CrashLoopBackOff for payments-api | app-team-payments | 4h

## Data Gaps
Metrics server missing; using static pod status only.
```

> Real output varies; empty lists automatically render 'No data available.'

## Troubleshooting
Issue | Cause | Resolution
----- | ----- | ---------
401 Azure error | Key or endpoint mismatch | Verify full deployment URL & API key
Empty sections | Insufficient RBAC permissions | Apply provided RBAC or adjust role
Missing metrics fields | metrics-server absent | Deploy metrics-server or ignore
ImportError kubernetes | Dependency not installed | `pip install -r requirements.txt`
Async job stuck running | LLM timeout / network | Check logs; consider retry or timeout wrapper
Report missing file | Volume permission or write error | Ensure writable `reports/` directory

## Logging
Structured JSON to stdout, example:
```json
{"ts":"2025-09-22T12:35:00Z","level":"INFO","logger":"app","message":"scan_request_start"}
```
Increase verbosity:
```bash
export LOG_LEVEL=DEBUG
```

## Future Enhancements
- Add RBAC audit & image vulnerability summary
- Support streaming partial results
- Add Prometheus exporter endpoint

---

