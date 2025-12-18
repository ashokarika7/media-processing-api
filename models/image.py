from typing import Optional
from datetime import datetime
from sqlmodel import SQLModel, Field

class Image(SQLModel, table=True):
    __tablename__ = "image"

    id: Optional[int] = Field(default=None, primary_key=True)
    status: str = Field(default="pending")
    raw_url: Optional[str] = None
    low_url: Optional[str] = None
    high_url: Optional[str] = None
    medium_url: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)