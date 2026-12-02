from sqlalchemy import Text
from sqlalchemy.orm import Mapped, mapped_column

from ..base import Base


class Agent(Base):
    __tablename__ = "agents"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
