from sqlalchemy import ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base


class ShiftRequiredQualification(Base):
    __tablename__ = "shift_required_qualifications"

    shift_id: Mapped[str] = mapped_column(
        Text, ForeignKey("shifts.id"), primary_key=True
    )
    qualification_code: Mapped[str] = mapped_column(
        Text, ForeignKey("qualifications.code"), primary_key=True, index=True
    )
