import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from main import app
from database import Base, get_db

# 1. Baza de date separata exclusiv pentru teste
SQLALCHEMY_TEST_DATABASE_URL = "sqlite:///./test.db"

engine_test = create_engine(
    SQLALCHEMY_TEST_DATABASE_URL,
    connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine_test)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


# Deturnam get_db catre baza de date de test
app.dependency_overrides[get_db] = override_get_db

client = TestClient(app)


# Fixture pytest: creeaza tabelele curate inainte de fiecare test si le sterge la final
@pytest.fixture(autouse=True)
def pregateste_baza_de_date():
    Base.metadata.create_all(bind=engine_test)
    yield
    Base.metadata.drop_all(bind=engine_test)


# --- TESTE AUTOMATE ---

def test_creare_lead_valid():
    payload = {
        "nume": "Test Client",
        "email": "client@test.ro",
        "buget": 1200,
        "status": "nou"
    }
    response = client.post("/leads/", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["nume"] == "Test Client"
    assert data["id"] == 1
    assert data["notes"] == []


def test_validare_email_invalid_si_buget_negativ():
    payload_gresit = {
        "nume": "Client Gresit",
        "email": "nu-este-email",
        "buget": -50
    }
    response = client.post("/leads/", json=payload_gresit)
    assert response.status_code == 422


def test_relatie_one_to_many_lead_si_notite():
    # 1. Cream un lead
    lead_resp = client.post("/leads/", json={
        "nume": "Andrei CRM",
        "email": "andrei@crm.ro",
        "buget": 3000
    })
    lead_id = lead_resp.json()["id"]

    # 2. Adaugam o notita pe acel lead
    note_resp = client.post(f"/leads/{lead_id}/notes", json={
        "continut": "Clientul vrea oferta pana vineri"
    })
    assert note_resp.status_code == 201
    assert note_resp.json()["lead_id"] == lead_id

    # 3. Verificam ca GET /leads/{id} returneaza notita imbricata
    get_lead_resp = client.get(f"/leads/{lead_id}")
    assert get_lead_resp.status_code == 200
    notes = get_lead_resp.json()["notes"]
    assert len(notes) == 1
    assert notes[0]["continut"] == "Clientul vrea oferta pana vineri"


def test_filtrare_si_sortare_leads():
    client.post("/leads/", json={"nume": "Lead Mic", "email": "mic@test.ro", "buget": 200, "status": "nou"})
    client.post("/leads/", json={"nume": "Lead Mare", "email": "mare@test.ro", "buget": 5000, "status": "contactat"})

    response = client.get("/leads/?min_buget=1000&sort_by=buget&order=desc")
    assert response.status_code == 200
    rezultate = response.json()
    assert len(rezultate) == 1
    assert rezultate[0]["nume"] == "Lead Mare"


def test_lead_inexistent_returneaza_404():
    response = client.get("/leads/9999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Lead not found"