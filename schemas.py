from dataclasses import field

from pydantic import BaseModel, ConfigDict, EmailStr, Field
from datetime import datetime

### --- Scheme pentru Note ---
class NoteBase(BaseModel):
    continut: str = Field(min_length=2, max_length=500, description="Continutul notitei / interactiunii")

class NoteCreate(NoteBase):
    pass

class NoteResponse(NoteBase):
    id: int
    created_at: datetime
    lead_id: int

    model_config = ConfigDict(from_attributes=True)

### --- Scheme pentru Lead ---
class LeadBase(BaseModel):
    nume: str = Field(min_length=2, max_length=50, description="Numele complet al lead-ului")
    email: str = Field(description="Adresa de email valida")
    buget: int = Field(gt=0,description="Bugetul minim alocat, strict pozitiv")
    status: str = Field(default = "nou", description="Statusul curent al lead-ului")

class LeadCreate(LeadBase):
    pass

class LeadResponse(LeadBase):
    id: int
    notes: list[NoteResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)

class LeadUpdateStatus(BaseModel):
    status: str = Field(min_length=2, max_length=30)

class RawLeadInput(BaseModel):
    text: str = Field(min_length=10, max_length=2000)

class LeadAIExtract(BaseModel):
    nume: str
    email: str
    buget: int
    status: str = "nou"

class AgentRequest(BaseModel):
    mesaj: str = Field(min_length=2)

class AgentResponse(BaseModel):
    raspuns: str
    unelte_folosite: list[str]

class SemanticSearchResult(BaseModel):
    note_id: int
    lead_id: int
    coninut: str
    scor: float