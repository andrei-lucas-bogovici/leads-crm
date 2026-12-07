import os
from dotenv import load_dotenv
from google import genai
from google.genai import types
from schemas import LeadAIExtract, LeadCreate
from sqlalchemy import select
from sqlalchemy.orm import Session
from models import Lead
import math

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

MODEL_ID = "gemini-3.5-flash-lite"

EMBEDDING_MODEL = "gemini-embedding-001"


async def extrage_lead_din_text(text_brut: str) -> LeadCreate:
    prompt = f"""
    Analizează mesajul de mai jos și extrage datele potențialului client (lead).
    Reguli:
    - Dacă bugetul nu este menționat explicit, estimează o valoare realistă minimă (ex. 500).
    - Statusul implicit trebuie să fie 'nou'.

    Mesaj client:
    {text_brut}
    """

    response = await client.aio.models.generate_content(
        model=MODEL_ID,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=LeadAIExtract,
            temperature=0.1,
        ),
    )

    # Validăm datele extrase de AI prin regulile stricte din LeadCreate (EmailStr, buget > 0)
    return LeadCreate(**response.parsed.model_dump())

async def ruleaza_agent_crm(mesaj_utilizator: str, db: Session) -> tuple[str, list[str]]:
    unelte_folosite: list[str] = []

    def cauta_lead_dupa_email(email: str) -> dict:
        """Caută un lead în baza de date după adresa exactă de email."""
        unelte_folosite.append("cauta_lead_dupa_email")
        lead = db.scalars(select(Lead).where(Lead.email == email)).first()
        if not lead:
            return {"gasit": False, "mesaj": f"Nu există niciun lead cu email-ul {email}."}
        return {
            "gasit": True,
            "id": lead.id,
            "nume": lead.nume,
            "email": lead.email,
            "buget": lead.buget,
            "status": lead.status,
        }

    def actualizeaza_buget_lead(email: str, buget_nou: int) -> dict:
        """Actualizează bugetul unui lead existent identificat prin adresa de email."""
        unelte_folosite.append("actualizeaza_buget_lead")
        lead = db.scalars(select(Lead).where(Lead.email == email)).first()
        if not lead:
            return {"succes": False, "mesaj": f"Lead-ul {email} nu a fost găsit."}
        buget_vechi = lead.buget
        lead.buget = buget_nou
        db.commit()
        db.refresh(lead)
        return {
            "succes": True,
            "nume": lead.nume,
            "buget_vechi": buget_vechi,
            "buget_nou": buget_nou,
        }

    response = await client.aio.models.generate_content(
        model=MODEL_ID,
        contents=mesaj_utilizator,
        config=types.GenerateContentConfig(
            system_instruction="Ești un asistent CRM. Folosește uneltele disponibile pentru a căuta sau actualiza lead-uri și răspunde concis în română.",
            tools=[cauta_lead_dupa_email, actualizeaza_buget_lead],
            temperature=0.2,
        ),
    )

    return response.text or "Nu am putut genera un răspuns.", unelte_folosite

async def genereaza_embedding(text: str) -> list[float]:
    """Genereaza embedding"""
    response = await client.aio.models.embed_content(model=EMBEDDING_MODEL, contents=text)
    return response.embeddings[0].values

def cosine_similarity(v1: list[float], v2: list[float]) -> float:
    dot_product = sum(a * b for a, b in zip(v1, v2))
    norm1 = math.sqrt(sum(a ** 2 for a in v1))
    norm2 = math.sqrt(sum(b ** 2 for b in v2))
    if norm1 == 0 or norm2 == 0:
        return 0.0
    return dot_product / (norm1 * norm2)

