from sqlalchemy import Text
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base


class Qualification(Base):
    __tablename__ = "qualifications"

    code: Mapped[str] = mapped_column(Text, primary_key=True)
