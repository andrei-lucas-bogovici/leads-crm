# Leads CRM API

Backend service for managing sales leads, notes, semantic search, and asynchronous webhook notifications. Built with FastAPI, PostgreSQL (`pgvector`), Redis, and ARQ.

## Architecture

```text
Client -> FastAPI (leads-api) -> PostgreSQL (leads, notes, vector embeddings)
                |
                +-> Redis (job queue) -> ARQ Worker -> External Webhook (n8n)
```

When a high-value lead (`buget >= 1000`) is created, the API enqueues a job in Redis and returns `201 Created` immediately instead of waiting on external HTTP calls. The separate `worker` container consumes jobs asynchronously and handles downstream failures with progressive backoff retries (`5s`, `10s`, `15s`, up to 3 attempts).

## Tech Stack

- **API & Validation:** Python 3.12, FastAPI, Pydantic
- **Database & Migrations:** PostgreSQL, `pgvector`, SQLAlchemy, Alembic
- **Async Queue & Worker:** Redis, ARQ, `httpx`
- **Containerization:** Docker, Docker Compose

## Services (`docker-compose.yml`)

- `db` — PostgreSQL instance with `pgvector` support
- `redis` — In-memory broker for the ARQ job queue
- `leads-api` — FastAPI application running on port `8000` (manages Redis connection pool via `lifespan`)
- `worker` — Dedicated ARQ consumer running `job_trimite_lead_la_n8n`

## API Endpoints

All endpoints require the `x-api-key` request header.

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/leads/` | Create a lead (enqueues webhook job if `buget >= 1000`) |
| `GET` | `/leads/` | List all leads |
| `GET` | `/leads/{lead_id}` | Get lead details |
| `PUT` | `/leads/{lead_id}` | Update lead |
| `DELETE` | `/leads/{lead_id}` | Delete lead |
| `PATCH` | `/leads/{lead_id}/status` | Update lead status |
| `POST` | `/leads/{lead_id}/notes` | Add a note to a lead |
| `GET` | `/leads/{lead_id}/notes` | List notes for a lead |
| `GET` | `/leads/semantic-search` | Vector similarity search across lead notes |
| `POST` | `/leads/ai-extract` | Extract structured lead data from unstructured text |
| `POST` | `/leads/ai_agent` | Conversational agent endpoint |

## Local Setup

1. Clone the repository and create your `.env` file from the template:

```bash
cp .env.example .env
```

2. Fill in your environment variables in `.env` (`API_KEY`, database credentials, AI key, and `N8N_WEBHOOK_URL`).

3. Build and start all containers:

```bash
docker compose up --build
```

4. Apply database migrations (if running on a fresh database):

```bash
docker compose exec leads-api alembic upgrade head
```

5. Access the interactive Swagger UI at `http://localhost:8000/docs`.