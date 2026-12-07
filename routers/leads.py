from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import get_db
from models import Lead, Note
from schemas import (
    LeadCreate,
    LeadResponse,
    NoteCreate,
    NoteResponse,
    LeadUpdateStatus,
    AgentResponse,
    AgentRequest,
    SemanticSearchResult,
    RawLeadInput,
)
from security import verifica_api_key
from ai_service import (
    extrage_lead_din_text,
    ruleaza_agent_crm,
    genereaza_embedding,
    cosine_similarity,
)

router = APIRouter(
    prefix="/leads",
    tags=["Leads"],
    dependencies=[Depends(verifica_api_key)],
)


@router.post("/", response_model=LeadResponse, status_code=201)
async def create_lead(
    lead: LeadCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    db_lead = Lead(
        nume=lead.nume,
        email=lead.email,
        buget=lead.buget,
        status=lead.status,
    )
    db.add(db_lead)
    db.commit()
    db.refresh(db_lead)

    if db_lead.buget >= 1000:
        await request.app.state.redis.enqueue_job(
            "job_trimite_lead_la_n8n",
            {
                "id": db_lead.id,
                "nume": db_lead.nume,
                "email": db_lead.email,
                "buget": db_lead.buget,
                "status": db_lead.status,
            },
        )

    return db_lead


@router.get("/", response_model=list[LeadResponse])
def get_leads(
    skip: int = Query(default=0, ge=0, description="Numarul de inregistrari sarite (offset)"),
    limit: int = Query(default=10, ge=1, le=100, description="Numarul maxim de rezultate returnate"),
    status: str | None = Query(default=None, description="Filtrare exacta dupa status (ex: nou, contactat)"),
    min_buget: int | None = Query(default=None, ge=0, description="Buget minim"),
    search: str | None = Query(default=None, min_length=1, description="Cautare partiala in nume"),
    sort_by: str = Query(default="id", description="Coloana de sortare: id, nume, buget, status"),
    order: str = Query(default="asc", pattern="^(asc|desc)$", description="Directia sortarii: asc sau desc"),
    db: Session = Depends(get_db),
):
    query = select(Lead)

    if status is not None:
        query = query.where(Lead.status == status)

    if min_buget is not None:
        query = query.where(Lead.buget >= min_buget)

    if search is not None:
        query = query.where(Lead.nume.ilike(f"%{search}%"))

    coloane_sortare = {
        "id": Lead.id,
        "nume": Lead.nume,
        "buget": Lead.buget,
        "status": Lead.status,
    }
    if sort_by not in coloane_sortare:
        raise HTTPException(
            status_code=400,
            detail=f"Camp invalid pentru sortare: '{sort_by}'. Valori permise: {list(coloane_sortare.keys())}",
        )

    coloana = coloane_sortare[sort_by]
    if order == "desc":
        query = query.order_by(coloana.desc())
    else:
        query = query.order_by(coloana.asc())

    query = query.offset(skip).limit(limit)

    leads = db.scalars(query).all()
    return leads


@router.get("/semantic-search", response_model=list[SemanticSearchResult])
async def semantic_search(
    q: str = Query(..., min_length=2),
    top_k: int = Query(default=3, ge=1, le=20),
    db: Session = Depends(get_db),
):
    query_vector = await genereaza_embedding(q)
    notes = db.scalars(select(Note).where(Note.embedding.is_not(None))).all()

    rezultate = []
    for note in notes:
        scor = cosine_similarity(query_vector, note.embedding)
        rezultate.append(
            {
                "note_id": note.id,
                "lead_id": note.lead_id,
                "continut": note.continut,
                "scor": round(scor, 4),
            }
        )

    rezultate.sort(key=lambda x: x["scor"], reverse=True)
    return rezultate[:top_k]


@router.get("/{lead_id}", response_model=LeadResponse)
def get_lead(lead_id: int, db: Session = Depends(get_db)):
    query = select(Lead).where(Lead.id == lead_id)
    lead = db.scalars(query).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    return lead


@router.put("/{lead_id}", response_model=LeadResponse)
def update_lead(lead_id: int, date_noi: LeadCreate, db: Session = Depends(get_db)):
    query = select(Lead).where(Lead.id == lead_id)
    lead = db.scalars(query).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    lead.nume = date_noi.nume
    lead.email = date_noi.email
    lead.buget = date_noi.buget
    lead.status = date_noi.status

    db.commit()
    db.refresh(lead)
    return lead


@router.patch("/{lead_id}/status", response_model=LeadResponse)
def update_lead_status(lead_id: int, date_status: LeadUpdateStatus, db: Session = Depends(get_db)):
    query = select(Lead).where(Lead.id == lead_id)
    lead = db.scalars(query).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    lead.status = date_status.status
    db.commit()
    db.refresh(lead)
    return lead


@router.delete("/{lead_id}")
def delete_lead(lead_id: int, db: Session = Depends(get_db)):
    query = select(Lead).where(Lead.id == lead_id)
    lead = db.scalars(query).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    db.delete(lead)
    db.commit()
    return {"message": f"Lead-ul cu id-ul {lead_id} a fost sters cu succes"}


# --- Endpoint-uri pentru Relatia One-to-Many (Notes) ---

@router.post("/{lead_id}/notes", response_model=NoteResponse, status_code=201)
async def create_note_for_lead(lead_id: int, note: NoteCreate, db: Session = Depends(get_db)):
    query = select(Lead).where(Lead.id == lead_id)
    lead = db.scalars(query).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    vector = await genereaza_embedding(note.continut)
    db_note = Note(continut=note.continut, lead_id=lead_id, embedding=vector)
    db.add(db_note)
    db.commit()
    db.refresh(db_note)
    return db_note


@router.get("/{lead_id}/notes", response_model=list[NoteResponse])
def get_notes_for_lead(lead_id: int, db: Session = Depends(get_db)):
    query = select(Lead).where(Lead.id == lead_id)
    lead = db.scalars(query).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    return lead.notes


@router.post("/ai-extract", response_model=LeadResponse, status_code=201)
async def create_lead_from_ai(payload: RawLeadInput, db: Session = Depends(get_db)):
    date_extrase = await extrage_lead_din_text(payload.text)
    db_lead = Lead(
        nume=date_extrase.nume,
        email=date_extrase.email,
        buget=date_extrase.buget,
        status=date_extrase.status,
    )
    db.add(db_lead)
    db.commit()
    db.refresh(db_lead)
    return db_lead


@router.post("/ai_agent", response_model=AgentResponse, status_code=201)
async def chat_cu_agent(payload: AgentRequest, db: Session = Depends(get_db)):
    try:
        raspuns, unelte = await ruleaza_agent_crm(payload.mesaj, db)
        return {"raspuns": raspuns, "unelte_folosite": unelte}
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Eroare AI: {str(e)}")