from datetime import date

from pydantic import BaseModel, Field


class Qualification(BaseModel):
    code: str
    expires_on: date = Field(alias="expiresOn")
