from pydantic import BaseModel, ConfigDict


class TemplateBase(BaseModel):
    type: str
    subject: str
    body: str


class TemplateCreate(TemplateBase):
    pass


class TemplateResponse(TemplateBase):
    model_config = ConfigDict(from_attributes=True)
    
    id: int
