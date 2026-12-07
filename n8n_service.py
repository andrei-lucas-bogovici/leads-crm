import httpx
import os

N8N_WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL", "http://localhost:5678/webhook-test/lead-nou")
async def trimite_lead_la_n8n(lead_data: dict) -> None:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response =await client.post(N8N_WEBHOOK_URL, json=lead_data)
            response.raise_for_status()
    except httpx.HTTPError as e:
        print(f"Eroare webhook n8n: {e}")
