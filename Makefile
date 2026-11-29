.PHONY: up down build-image demo chaos

up:
	docker rm -f localstack 2>/dev/null || true
	docker run -d --name localstack -p 4566:4566 -e SERVICES=s3,kms,iam,sts localstack/localstack:3.7
	kind create cluster --config kind-config.yaml || true
	$(MAKE) build-image

build-image:
	docker build -t byoc-inference-gateway:1.0.0 workloads/inference-gateway/
	kind load docker-image byoc-inference-gateway:1.0.0 --name byoc-data-plane

demo:
	AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test AWS_DEFAULT_REGION=us-east-1 \
		python3 platform-cli/tenantctl.py onboard --tenant acme-corp --tier dedicated-gpu

chaos:
	python3 chaos-drills/simulate-outage.py

down:
	kind delete cluster --name byoc-data-plane || true
	docker rm -f localstack || true
