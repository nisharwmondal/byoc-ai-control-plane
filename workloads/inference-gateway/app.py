import hashlib
import os
import random
import time
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response

TENANT_ID = os.getenv("TENANT_ID", "default-tenant")
COMPUTE_TIER = os.getenv("COMPUTE_TIER", "standard")
ARTIFACTS_BUCKET = os.getenv("ARTIFACTS_BUCKET", "byoc-ai-artifacts-default")

app = FastAPI(title="BYOC AI Inference Gateway", version="1.0.0")

# Prometheus Golden Signals Metrics
REQUEST_COUNT = Counter(
    "inference_requests_total",
    "Total inference requests processed",
    ["tenant", "tier", "status"]
)
REQUEST_LATENCY = Histogram(
    "inference_request_duration_seconds",
    "End-to-end inference latency in seconds",
    ["tenant", "tier"],
    buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5]
)
TOKENS_PROCESSED = Counter(
    "inference_tokens_total",
    "Total input/output tokens processed",
    ["tenant", "tier"]
)


class InferenceRequest(BaseModel):
    prompt: str
    model: str = "byoc-embed-v1"
    simulate_latency_ms: int = 0


@app.get("/healthz")
def healthz():
    return {
        "status": "healthy",
        "tenant": TENANT_ID,
        "tier": COMPUTE_TIER,
        "artifacts_bucket": ARTIFACTS_BUCKET
    }


@app.get("/metrics")
def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/v1/predict")
def predict(payload: InferenceRequest):
    start = time.perf_counter()
    if not payload.prompt.strip():
        REQUEST_COUNT.labels(tenant=TENANT_ID, tier=COMPUTE_TIER, status="400").inc()
        raise HTTPException(status_code=400, detail="Prompt cannot be empty")

    # Simulate realistic inference compute (faster on dedicated-gpu tier)
    base_delay = 0.015 if COMPUTE_TIER == "dedicated-gpu" else 0.045
    extra_delay = (payload.simulate_latency_ms / 1000.0) if payload.simulate_latency_ms > 0 else random.uniform(0.005, 0.02)
    time.sleep(base_delay + extra_delay)

    # Deterministic 8-dim mock embedding vector
    digest = hashlib.sha256(payload.prompt.encode()).digest()
    embedding = [round((b / 255.0) * 2 - 1, 4) for b in digest[:8]]
    token_count = max(1, len(payload.prompt.split()))

    elapsed = time.perf_counter() - start
    REQUEST_COUNT.labels(tenant=TENANT_ID, tier=COMPUTE_TIER, status="200").inc()
    REQUEST_LATENCY.labels(tenant=TENANT_ID, tier=COMPUTE_TIER).observe(elapsed)
    TOKENS_PROCESSED.labels(tenant=TENANT_ID, tier=COMPUTE_TIER).inc(token_count)

    return {
        "tenant": TENANT_ID,
        "tier": COMPUTE_TIER,
        "model": payload.model,
        "tokens": token_count,
        "latency_ms": round(elapsed * 1000, 2),
        "embedding_preview": embedding
    }
