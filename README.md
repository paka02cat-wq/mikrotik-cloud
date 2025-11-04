# Cloud-Based MikroTik Hotspot & M-Pesa Billing SaaS

A multi-tenant SaaS platform that automates the full lifecycle of public WiFi hotspot users: captive portal selection, M-Pesa STK Push payment via Daraja API, and automatic access provisioning on MikroTik Hotspot (RouterOS API and/or RADIUS). Designed for ISPs, hotels, cafes, and residential estates.

## Core Features
- ✅ **White-labeled captive portal** per tenant with dynamic plan display
- ✅ **M-Pesa STK Push** (Lipa Na M-Pesa Online) - Full implementation
- ✅ **M-Pesa C2B** validation and secure callback handling
- ✅ **Automated MikroTik provisioning** (Hotspot & PPPoE) with time/bandwidth limits
- ✅ **Multi-tenant admin dashboard** for routers, plans, users, and analytics
- ✅ **Real-time payment tracking** with status polling and automatic provisioning
- ✅ **Comprehensive error handling** with structured logging
- ✅ **Analytics dashboard** with revenue reports and transaction history

## Tech Overview
- Backend: Python FastAPI, Postgres, Redis, Celery (future)
- Integrations: Safaricom Daraja API, MikroTik RouterOS API (8728), optional RADIUS
- Security: JWT auth, encryption for credentials, HTTPS everywhere

## Getting Started (dev)
1. Copy `.env.example` to `.env` and fill values
2. (Optional) Use `infra/docker-compose.yml` for local Postgres/Redis
3. Run FastAPI app from `backend` (to be added)

## Notes
- Callback URL must be public HTTPS (use ngrok for local testing)
- Never store M-Pesa PINs; only initiate STK Push
- Implement daily reconciliation in production