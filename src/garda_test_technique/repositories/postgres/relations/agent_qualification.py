from datetime import date

from sqlalchemy import Date, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base


class AgentQualification(Base):
    __tablename__ = "agent_qualifications"

    agent_id: Mapped[str] = mapped_column(
        Text, ForeignKey("agents.id"), primary_key=True
    )
    qualification_code: Mapped[str] = mapped_column(
        Text, ForeignKey("qualifications.code"), primary_key=True, index=True
    )
    expires_on: Mapped[date] = mapped_column(Date)
