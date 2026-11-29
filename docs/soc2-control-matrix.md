# SOC 2 Control Mapping



| SOC 2 Criteria | Control Objective | Automated Techincal Enforcement

| **CC6.1** (Logical Access) | Isolated customer data places and compute | Dedicated Terraform workspaces + k8s namespaces + default-deny `NetworkPolicy` | 
| **CC6.6** (Boundary Protection) | Prevent unauthorized container privilege escalation | Non-root `UID 65532`, `readOnlyRootFilesystem: true`, `allowPrivilegeEscalation: false`, dropped capabilities |
| **CC6.7** (Encryption at Rest) | Encrypt model artifacts and audit trails | Customer-managed KMS Keys (`enable_key_rotation=true`) + S3 SSE-KMS + Public Access Block | 
| **C7.1** (System Monitoring) | Detect anomalies and SLO degradation | Prometheus `/metrics` scraping, P99 latency alerts, and `chaos-drills/` validation | 
| **CC8.1** (Change Management) | Automated security gates before deployment | Github Actions running `terraform validate`, `checkov` policy scans, and `trivy` CVE scans |

