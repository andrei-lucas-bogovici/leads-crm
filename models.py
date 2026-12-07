from sqlalchemy.orm import Mapped, mapped_column, relationship
from database import Base
from sqlalchemy import ForeignKey, DateTime, func, JSON
from datetime import datetime

class Lead(Base):
    __tablename__ = "leads"

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    nume: Mapped[str]
    email: Mapped[str]
    buget: Mapped[int]
    status: Mapped[str] = mapped_column(default="nou")

    ### Relatia One-to-Many:Un lead are o lista de obiecte Note
    notes: Mapped[list["Note"]] = relationship(
        back_populates="lead",
        cascade="all, delete-orphan",
    )

class Note(Base):
    __tablename__ = "notes"
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    continut: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    embedding: Mapped[list[float] | None] = mapped_column(JSON, nullable=True)

    ### Cheia straina catre tabelul 'leads'
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id"))

    ### Legatura inversa catre parintele Lead
    lead: Mapped["Lead"] = relationship(back_populates="notes")