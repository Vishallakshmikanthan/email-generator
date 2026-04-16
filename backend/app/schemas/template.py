from typing import Optional
from pydantic import BaseModel, ConfigDict


class TemplateBase(BaseModel):
    type: str
    subject: str
    body: str


class TemplateCreate(TemplateBase):
    pass


class TemplateUpdate(BaseModel):
    type: Optional[str] = None
    subject: Optional[str] = None
    body: Optional[str] = None


class TemplateResponse(TemplateBase):
    model_config = ConfigDict(from_attributes=True)
    
    id: int
