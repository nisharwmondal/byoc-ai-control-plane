# BYOC AI Control Plane (`byoc-ai-control-plane`)

An open-source **Internal Developer Platform (IDP)** and **Bring-Your-Own-Cloud (BYOC)** orchestration engine for provisioning isolated, SOC 2-compliant AI inference data planes.

Prometheus automatically discoveres every onboarded tenant via `ServiceMonitor` and scrapes Golden Signals (`/metrics`). Below is the live Grafana dashboard captured during a simulate latency spike and pod termination. (`make chaos`) :

![BYOC Inference Grafana](docs/images/byoc-grafana.png)

## Architecture

```mermaid
flowchart LR
    Dev[Platform Engineer / CI] -->|tenantctl onboard| CLI[tenantctl.py CLI]
    subgraph ControlPlane[SaaS Control Plane]
        CLI --> TF[Terraform Workspaces]
        CLI --> Helm[Helm Chart Engine]
    end
    subgraph CustomerBYOC[Customer BYOC Environment]
        TF -->|CMK + Encrypted S3| Cloud[(AWS / LocalStack)]
        Helm -->|Namespace + NetworkPolicy| K8s[Kubernetes Data Plane]
        K8s --> Pod[FastAPI Inference Gateway]
        Pod -->|Metrics| Prom[Prometheus SLO Alerts]
    end
```

## Key Engineering Highlights
* **Self-Service IDP (`platform-cli/tenantctl.py`):** One-command customer onboarding/offboarding managing Terraform state isolation and Kubernetes namespace bootstrapping.
* **SOC 2 Guardrails (`terraform/modules/soc2-guardrails/`):** Enforces customer-managed KMS keys with rotation, private encrypted S3 buckets, and mandatory compliance tagging—validated via **Checkov** in CI.
* **Hardened Kubernetes Workloads (`workloads/helm-charts/`):** Non-root containers (`UID 65532`), read-only root filesystems, strict `NetworkPolicy` tenant isolation, `HorizontalPodAutoscaler`, and `PodDisruptionBudgets`.
* **SRE Observability & Chaos Testing (`observability/`, `chaos-drills/`):** Prometheus Golden Signals (`/metrics`), P99 latency SLO burn-rate alerts, and automated fault-injection drills.

## Quickstart (100% Local & Free)

```bash
# 1. Spin up LocalStack (AWS) + multi-node Kind cluster + build container
make up

# 2. Provision an isolated customer BYOC environment
python3 -m venv .venv && source .venv/bin/activate
pip install typer rich
make demo

# 3. Test live AI inference & Prometheus metrics
kubectl -n tenant-acme-corp port-forward svc/byoc-acme-corp-gateway 8080:8000 &
curl -X POST http://localhost:8080/v1/predict -H "Content-Type: application/json" -d '{"prompt":"test inference"}'
curl -s http://localhost:8080/metrics | grep inference_

# 4. Run chaos drill (latency spike + pod termination)
make chaos
```
