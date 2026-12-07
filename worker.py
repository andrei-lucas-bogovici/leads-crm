import os
from dotenv import load_dotenv
from arq import Retry
from arq.connections import RedisSettings
import httpx


load_dotenv()

N8N_WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL", "http://localhost:5678/webhook-test/lead-nou")
REDIS_HOST = os.getenv("REDIS_HOST", "redis")

async def job_trimite_lead_la_n8n(ctx: dict, lead_data: dict) ->str:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
           response = await client.post(N8N_WEBHOOK_URL, json=lead_data)
           response.raise_for_status()
        return f"{lead_data.get("id")}"
    except httpx.HTTPError as e:
        incercare = ctx.get("job_try", 1)
        print(f"Eroare incercarea {incercare}: {e}")
        raise Retry(defer=incercare * 5)

class WorkerSettings:
    functions = [job_trimite_lead_la_n8n]
    redis_settings = RedisSettings(host=REDIS_HOST, port=6379)
    max_tries = 3