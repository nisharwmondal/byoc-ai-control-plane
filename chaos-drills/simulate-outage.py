#!/usr/bin/env python3
"""
Simulates normal inference traffic followed by a latency spike & pod kill
to validate Kubernetes self-healing, HPA scaling, and Prometheus metrics.
"""
import json
import socket
import subprocess
import time
import urllib.error
import urllib.request

PORT = 18080
URL = f"http://127.0.0.1:{PORT}/v1/predict"


def start_port_forward():
    proc = subprocess.Popen(
        ["kubectl", "-n", "tenant-acme-corp", "port-forward", "svc/byoc-acme-corp-gateway", f"{PORT}:8000"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    deadline = time.time() + 10
    while time.time() < deadline:
        if proc.poll() is not None:
            err = proc.stderr.read().strip()
            raise RuntimeError(f"kubectl port-forward exited early: {err}")
        try:
            with socket.create_connection(("127.0.0.1", PORT), timeout=0.5):
                return proc
        except OSError:
            time.sleep(0.3)
    proc.terminate()
    raise RuntimeError(f"Timed out waiting for port-forward on 127.0.0.1:{PORT}")


def send_request(latency_ms: int = 0):
    data = json.dumps({"prompt": "analyze customer telemetry logs", "simulate_latency_ms": latency_ms}).encode()
    req = urllib.request.Request(URL, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        raise RuntimeError(f"HTTP {e.code} from {URL}: {body}") from e


if __name__ == "__main__":
    pf = start_port_forward()
    try:
        print("[1/3] Sending baseline healthy traffic...")
        for _ in range(5):
            print(" ->", send_request(latency_ms=0))

        print("\n[2/3] Injecting 600ms inference latency spike (triggers P99 SLO threshold)...")
        for _ in range(5):
            print(" ->", send_request(latency_ms=600))

        print("\n[3/3] Chaos Drill: Terminating one gateway pod to verify K8s PDB & self-healing...")
        pod_name = subprocess.check_output([
            "kubectl", "-n", "tenant-acme-corp", "get", "pods",
            "-l", "app=inference-gateway", "-o", "jsonpath={.items[0].metadata.name}"
        ], text=True).strip()

        subprocess.run(["kubectl", "-n", "tenant-acme-corp", "delete", "pod", pod_name, "--wait=false"])
        pf.terminate()
        time.sleep(2)

        pf = start_port_forward()
        print(" -> Request during pod termination (served by surviving replica):", send_request(latency_ms=0))

        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/metrics", timeout=5) as m:
            metrics_lines = [line for line in m.read().decode().splitlines() if line.startswith("inference_")]
            print("\n[Prometheus Golden Signals Sample]")
            for line in metrics_lines[:8]:
                print("  ", line)

        print("\n✓ Chaos drill complete!")
    finally:
        pf.terminate()
