from sqlalchemy import ForeignKey, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base


class Assignment(Base):
    __tablename__ = "assignments"
    __table_args__ = (
        UniqueConstraint("shift_id", "agent_id", name="uq_assignments_shift_agent"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    shift_id: Mapped[str] = mapped_column(Text, ForeignKey("shifts.id"))
    agent_id: Mapped[str] = mapped_column(Text, ForeignKey("agents.id"), index=True)
