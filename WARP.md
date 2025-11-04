# WARP.md

This file provides guidance to WARP (warp.dev) when working with code in this repository.

## Overview
- Monorepo layout:
  - `backend/` — FastAPI service (current working app at `backend/app/main.py`, exposes `GET /health`).
  - `frontend/` — placeholder; framework not yet chosen.
  - `infra/` — Docker Compose for Postgres and Redis (`infra/docker-compose.yml`).
- Domain: multi-tenant SaaS for MikroTik Hotspot + M-Pesa billing.
- Planned backend modules (from `backend/README.md`): Auth/JWT + tenancy, M-Pesa Daraja OAuth + STK push + callback handler, MikroTik RouterOS API client orchestration, Postgres models/migrations, Celery (future).
- External integrations: Safaricom Daraja API, MikroTik RouterOS API (default 8728), optional RADIUS.

Important notes (from `README.md`):
- Use a `.env` file (based on a `.env.example` template) for configuration.
- `infra/docker-compose.yml` can run Postgres and Redis locally.
- M-Pesa callback URL must be publicly reachable over HTTPS (e.g., via ngrok). Do not store PINs; only initiate STK Push.

## Common commands

Backend — create virtualenv and install deps
```bash path=null start=null
python -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
```
```powershell path=null start=null
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
```

Run backend (from `backend/`)
```bash path=null start=null
uvicorn app.main:app --reload --port 8000
```

Infra services (Postgres, Redis)
```bash path=null start=null
docker compose -f infra/docker-compose.yml up -d
# tear down
docker compose -f infra/docker-compose.yml down -v
```

Linting/formatting
- No linter/formatter config is present in the repo. If you add tools (e.g., ruff/black), include their commands here.

Migrations (Alembic)
```bash path=null start=null
# install dev deps
pip install -r backend/requirements-dev.txt
# run migrations
alembic -c backend/alembic.ini upgrade head
```

Testing
- No test framework/config is present in the repo. If `pytest` is adopted, typical commands are:
```bash path=null start=null
# run all tests
pytest -q
# run a single test file
pytest tests/test_example.py -q
# filter by test name
pytest -k "test_health" -q
```

Seed data
```powershell path=null start=null
python backend/scripts/seed.py
```

## Architecture quickstart
- API service is a FastAPI app initialized in `backend/app/main.py`.
- State services are externalized via Docker Compose (`infra/docker-compose.yml`), keeping the app process stateless.
- Tenancy, payment, and router orchestration are planned modules; expect request flows like: Captive portal → STK Push → Daraja callback → user provisioning in MikroTik (via RouterOS API) → access granted.
- Centralized M-Pesa C2B flow: `POST /api/mpesa/c2b/validate` (pre-check) and `POST /api/mpesa/c2b/confirm` (apply + log). Resolve tenant via shortcode, customer via BillRefNumber, and package via amount; then update MikroTik profile and extend service expiry.
- PPPoE and Hotspot supported per-tenant via `access_model` (hotspot|pppoe|both); profiles applied accordingly.
- Shared-schema persistence (created on startup): `tenants`, `tenant_packages`, `customers`, `mpesa_transactions`.
- Tenant ops: `POST /api/tenants` (onboard), `POST /api/tenants/{id}/test-connection`, `POST /api/tenants/{id}/register-mpesa` (uses central Daraja creds; requires PUBLIC_BASE_URL or MPESA_CALLBACK_URL). Transactions: `GET /api/tenants/{id}/transactions`.

## What to check first
- Environment variables: ensure a valid `.env` exists (as referenced in `README.md`).
- Health check: `GET http://localhost:8000/health` after starting uvicorn.
- If developing payment callbacks locally, expose the API via ngrok and configure the Daraja callback URL accordingly.
- For callbacks in prod, set an IP allowlist via `MPESA_CALLBACK_ALLOWLIST` (comma-separated IPs/CIDRs). If empty, all are allowed.

## AWS deployment plan (ECS Fargate)
- Disabled by default. Enable by setting `SECRET_KEY` and `ENABLE_AUTH=true`. Endpoints require scopes: admin (tenant ops), manage (packages/customers). M-Pesa callback remains unauthenticated.

## AWS deployment plan (ECS Fargate)
- Services:
  - Backend on ECS Fargate behind an ALB, image from ECR.
  - RDS Postgres and ElastiCache Redis in private subnets (Terraform modules included).
  - Route53 + ACM for domain/TLS via optional module; set `domain_name` and `hosted_zone_id`.
  - Optionally SQS for async callbacks.
- Networking:
  - One VPC, 2+ AZs; public subnets for ALB, private subnets for ECS/RDS/Redis; NAT for egress.
- Secrets/config:
  - Use AWS Secrets Manager/SSM Parameter Store for API keys, DB creds, and Daraja credentials.
- Repos/CI:
  - ECR repo per service; GitHub Actions builds and pushes images, then updates ECS service.

### Commands (AWS)
Docker build/push (backend)
```powershell path=null start=null
$REGION="<aws-region>"
$ACCOUNT_ID=(aws sts get-caller-identity --query Account --output text)
$REPO="mikrotik-mpesa-backend"
aws ecr get-login-password --region $REGION | docker login --username AWS --password-stdin $ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com
$IMAGE="$ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com/$REPO:dev"
docker build -t $IMAGE -f backend/Dockerfile .
docker push $IMAGE
```

Terraform (infra/aws/terraform)
```bash path=null start=null
cd infra/aws/terraform
terraform init
terraform workspace new dev || terraform workspace select dev
terraform apply \
  -var "project_name=mt-mpesa" \
  -var "environment=dev" \
  -var "region=<aws-region>" \
  -var "db_password=<db-password>" \
  -var "daraja_consumer_key=<ck>" \
  -var "daraja_consumer_secret=<cs>" \
  -var "daraja_passkey=<pk>"
```

GitHub Actions
- Workflow at `.github/workflows/deploy-backend.yml` builds/pushes to ECR and deploys the task to ECS.
- Secrets: `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`, `ECS_CLUSTER`, `ECS_SERVICE`.
- Task def: `infra/aws/ecs-taskdef.json` (update roles/region/account). The workflow renders it with the built image and deploys.
