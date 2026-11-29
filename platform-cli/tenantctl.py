#!/usr/bin/env python3
"""
tenantctl - Self-Service BYOC Tenant Provisioning CLI
Automates Terraform workspace isolation, SOC 2 tag enforcement, and K8s Helm deployment.
"""
import json
import subprocess
import sys
from pathlib import Path
import typer
from rich.console import Console
from rich.panel import Panel

app = typer.Typer(help="BYOC AI Control Plane - Tenant Lifecycle CLI")
console = Console()

ROOT_DIR = Path(__file__).resolve().parent.parent
TF_DIR = ROOT_DIR / "terraform" / "environments" / "localstack-byoc"
CHART_DIR = ROOT_DIR / "workloads" / "helm-charts" / "byoc-inference"


def run_cmd(cmd: list[str], cwd: Path | None = None) -> None:
    """Execute shell commands safely with streaming output."""
    console.print(f"[dim]$ {' '.join(cmd)}[/dim]")
    result = subprocess.run(cmd, cwd=cwd, text=True)
    if result.returncode != 0:
        console.print(f"[bold red]Command failed with exit code {result.returncode}[/bold red]")
        sys.exit(result.returncode)


@app.command()
def onboard(
    tenant_id: str = typer.Option(..., "--tenant", "-t", help="Unique customer tenant slug (e.g., acme-corp)"),
    tier: str = typer.Option("standard", "--tier", help="Compute tier: standard | dedicated-gpu"),
    data_residency: str = typer.Option("us-east-1", "--region", help="Customer cloud region for compliance"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Run terraform plan & helm template without applying"),
):
    """Provision an isolated BYOC tenant stack (Cloud Guardrails + K8s Namespace)."""
    console.print(Panel.fit(f"Onboarding BYOC Tenant: [bold cyan]{tenant_id}[/bold cyan]\nTier: {tier} | Region: {data_residency}"))

    TF_DIR.mkdir(parents=True, exist_ok=True)
    tfvars_file = TF_DIR / f"{tenant_id}.auto.tfvars.json"
    tenant_config = {
        "tenant_id": tenant_id,
        "compute_tier": tier,
        "aws_region": data_residency,
        "soc2_tags": {
            "TenantID": tenant_id,
            "DataClassification": "Confidential-PII",
            "ComplianceFramework": "SOC2-TypeII",
            "ManagedBy": "tenantctl"
        }
    }
    tfvars_file.write_text(json.dumps(tenant_config, indent=2))
    console.print(f"[green]✓[/green] Generated tenant configuration at {tfvars_file.name}")

    # 1. Terraform Cloud Guardrails
    run_cmd(["terraform", "init", "-input=false"], cwd=TF_DIR)
    subprocess.run(["terraform", "workspace", "new", tenant_id], cwd=TF_DIR, capture_output=True)
    run_cmd(["terraform", "workspace", "select", tenant_id], cwd=TF_DIR)

    namespace = f"tenant-{tenant_id}"

    if dry_run:
        run_cmd(["terraform", "plan", f"-var-file={tfvars_file.name}"], cwd=TF_DIR)
        run_cmd([
            "helm", "template", f"byoc-{tenant_id}", str(CHART_DIR),
            "--namespace", namespace,
            "--set", f"tenantId={tenant_id}",
            "--set", f"computeTier={tier}",
            "--set", f"awsRegion={data_residency}"
        ])
    else:
        run_cmd(["terraform", "apply", "-auto-approve", f"-var-file={tfvars_file.name}"], cwd=TF_DIR)

        # 2. Kubernetes Isolated Namespace & Helm Workload Deployment
        run_cmd([
            "helm", "upgrade", "--install", f"byoc-{tenant_id}", str(CHART_DIR),
            "--namespace", namespace,
            "--create-namespace",
            "--set", f"tenantId={tenant_id}",
            "--set", f"computeTier={tier}",
            "--set", f"awsRegion={data_residency}",
            "--wait", "--timeout", "120s"
        ])
        console.print(f"[bold green]✓ Tenant '{tenant_id}' BYOC data plane & K8s namespace '{namespace}' live![/bold green]")


@app.command()
def offboard(
    tenant_id: str = typer.Option(..., "--tenant", "-t", help="Tenant slug to decommission"),
    force: bool = typer.Option(False, "--force", help="Skip confirmation prompt"),
):
    """Safely tear down a tenant's K8s workload and isolated cloud resources."""
    if not force:
        typer.confirm(f"Are you sure you want to destroy all BYOC resources for '{tenant_id}'?", abort=True)

    namespace = f"tenant-{tenant_id}"
    subprocess.run(["helm", "uninstall", f"byoc-{tenant_id}", "--namespace", namespace], capture_output=True)
    subprocess.run(["kubectl", "delete", "namespace", namespace, "--ignore-not-found=true"], capture_output=True)

    tfvars_file = TF_DIR / f"{tenant_id}.auto.tfvars.json"
    run_cmd(["terraform", "workspace", "select", tenant_id], cwd=TF_DIR)
    run_cmd(["terraform", "destroy", "-auto-approve", f"-var-file={tfvars_file.name}"], cwd=TF_DIR)
    run_cmd(["terraform", "workspace", "select", "default"], cwd=TF_DIR)
    run_cmd(["terraform", "workspace", "delete", tenant_id], cwd=TF_DIR)

    if tfvars_file.exists():
        tfvars_file.unlink()
    console.print(f"[bold yellow]✓ Tenant '{tenant_id}' K8s workload and cloud state cleaned.[/bold yellow]")


if __name__ == "__main__":
    app()
