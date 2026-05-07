# AI Gateway Proxy

Production-grade reverse proxy for LLM APIs with authentication, rate limiting, usage tracking, and streaming support.

## Features

- 🔐 **API Key Authentication** — SHA-256 hashed keys, constant-time comparison, encrypted metadata
- 🚦 **Redis-backed Rate Limiting** — Sliding window per-key RPM/RPD with burst control
- 📊 **Usage Tracking & Analytics** — Token counts, latency, cost estimation per key/provider
- 🔄 **Streaming Support** — SSE forwarding for OpenAI, Anthropic, Fireworks without buffering
- 🛡️ **Security Hardening** — CORS, security headers, SSRF prevention, request size limits, path sanitization
- 📝 **Structured JSON Logging** — structlog with request ID tracing
- 🔑 **Admin Key Management** — Create, list, revoke, rotate, disable API keys
- 🏥 **Health Checks & Metrics** — `/health`, `/ready`, `/metrics` endpoints
- 🐳 **Docker Support** — Compose with PostgreSQL + Redis
- 🗃️ **PostgreSQL + Redis** — Async SQLAlchemy 2.0, Alembic migrations

## Architecture

```
Client ───> AI Gateway Proxy (FastAPI) ───> exe.dev Internal LLM Gateway
              │
              ├─ Auth (X-API-Key header)
              ├─ Rate Limiting (Redis)
              ├─ Usage Logging (PostgreSQL)
              ├─ Request ID Tracing
              └─ Streaming / Non-streaming forwarding
```

### Route Mapping

| External | Internal |
|---|---|
| `POST /v1/openai/{path}` | `http://169.254.169.254/gateway/llm/openai/{path}` |
| `POST /v1/anthropic/{path}` | `http://169.254.169.254/gateway/llm/anthropic/{path}` |
| `POST /v1/fireworks/{path}` | `http://169.254.169.254/gateway/llm/fireworks/{path}` |

### Project Structure

```
backend/
├── app/
│   ├── main.py                  # FastAPI app + lifespan
│   ├── api/
│   │   ├── routes/             # admin, proxy, health endpoints
│   │   ├── dependencies/       # auth injection
│   │   └── middleware/         # request_id, security, logging
│   ├── core/                    # config, security, encryption, rate_limit, logging
│   ├── models/                  # SQLAlchemy models (APIKey, RequestLog, UsageLog, AuditEvent)
│   ├── schemas/                 # Pydantic v2 schemas
│   ├── services/                # Business logic layer
│   ├── repositories/            # Data access layer
│   ├── db/                      # Async session, base
│   ├── proxy/                   # Handler, streaming, providers
│   └── utils/                   # Helpers
├── tests/                       # pytest suite
├── alembic/                     # DB migrations
├── docker/                      # Dockerfile, nginx.conf
├── scripts/                     # Admin bootstrap scripts
├── docker-compose.yml
└── requirements.txt
```

## Quick Start

### Prerequisites

- Python 3.12+
- PostgreSQL 16+
- Redis 7+

### 1. Start Infrastructure

```bash
cd backend
docker compose up -d postgres redis
```

### 2. Configure

```bash
cp .env.example .env
# Edit .env — set ENCRYPTION_KEY and ADMIN_API_KEY
```

Generate an encryption key:
```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

### 3. Install & Migrate

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
```

### 4. Run

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 5. Create an API Key

```bash
curl -X POST http://localhost:8000/admin/keys \
  -H "X-Admin-Key: YOUR_ADMIN_KEY" \
  -H "Content-Type: application/json" \
  -d '{"name": "My App", "scopes": ["openai", "anthropic", "fireworks"]}'
```

Save the `plain_key` from the response — it’s shown only once.

## Configuration

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://gateway:gateway@localhost:5432/gateway` | PostgreSQL connection |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection |
| `ENCRYPTION_KEY` | auto-generated | Fernet key for metadata encryption |
| `ADMIN_API_KEY` | auto-generated | Master admin key |
| `REQUEST_TIMEOUT_SECONDS` | `120` | Upstream request timeout |
| `MAX_REQUEST_SIZE_MB` | `10` | Max request body size |
| `LOG_LEVEL` | `INFO` | Logging level |
| `ENVIRONMENT` | `production` | `production` or `development` |
| `RATE_LIMIT_DEFAULT_RPM` | `60` | Default requests per minute |
| `RATE_LIMIT_DEFAULT_RPD` | `1000` | Default requests per day |
| `MAX_CONCURRENT_REQUESTS` | `100` | Max concurrent proxy requests |

## API Usage

### Proxy Endpoints

```bash
# OpenAI
curl -X POST https://your-domain/v1/openai/v1/chat/completions \
  -H "X-API-Key: gw_your_key" \
  -H "Content-Type: application/json" \
  -d '{"model": "gpt-4o", "messages": [{"role": "user", "content": "Hello"}]}'

# Anthropic
curl -X POST https://your-domain/v1/anthropic/v1/messages \
  -H "X-API-Key: gw_your_key" \
  -H "Content-Type: application/json" \
  -H "anthropic-version: 2023-06-01" \
  -d '{"model": "claude-sonnet-4-20250514", "max_tokens": 1024, "messages": [{"role": "user", "content": "Hello"}]}'

# Streaming
curl -N -X POST https://your-domain/v1/openai/v1/chat/completions \
  -H "X-API-Key: gw_your_key" \
  -H "Content-Type: application/json" \
  -d '{"model": "gpt-4o", "messages": [{"role": "user", "content": "Hello"}], "stream": true}'
```

### Admin Endpoints

```bash
# Create key
curl -X POST /admin/keys -H "X-Admin-Key: ..." -d '{"name": "Prod", "scopes": ["openai"]}'

# List keys
curl /admin/keys -H "X-Admin-Key: ..."

# Revoke key
curl -X DELETE /admin/keys/{id} -H "X-Admin-Key: ..."

# Rotate key
curl -X POST /admin/keys/{id}/rotate -H "X-Admin-Key: ..."

# Disable key
curl -X POST /admin/keys/{id}/disable -H "X-Admin-Key: ..."

# Usage stats
curl "/admin/usage?period=day" -H "X-Admin-Key: ..."

# Audit log
curl /admin/audit -H "X-Admin-Key: ..."
```

### Health

```bash
curl /health    # Service health + DB + Redis status
curl /ready     # Readiness probe (200/503)
curl /metrics   # Aggregate metrics (admin auth required)
```

## Security

- **API keys** hashed with SHA-256, verified with constant-time comparison
- **Sensitive metadata** encrypted with Fernet (AES-128-CBC)
- **Request ID tracing** on every request (UUID4)
- **SSRF prevention** — strict provider allowlist, path sanitization
- **Rate limiting** per key (RPM + RPD) via Redis sliding window
- **Request size limits** enforced by middleware
- **Security headers**: HSTS, X-Frame-Options, X-Content-Type-Options, CSP
- **Audit logging** for all admin operations

## Testing

```bash
cd backend
pytest -v          # 15 tests covering auth, proxy, admin, streaming, health
pytest --cov=app   # With coverage
```

## Deployment

### Docker Compose (full stack)

```bash
cd backend
cp .env.example .env  # Configure
docker compose up -d
```

### Systemd Service

```ini
[Unit]
Description=AI Gateway Proxy
After=network.target

[Service]
Type=exec
User=app
WorkingDirectory=/opt/aigateway/backend
EnvironmentFile=/opt/aigateway/backend/.env
ExecStart=/opt/aigateway/backend/.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
Restart=always

[Install]
WantedBy=multi-user.target
```

### Nginx Reverse Proxy

See `backend/docker/nginx.conf` for a production Nginx config with:
- SSL termination
- Rate limiting
- SSE/streaming support
- Proper timeout settings for LLM requests

## License

MIT
