from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict

from app.models.email import EmailStatus


class EmailBase(BaseModel):
    user_id: int
    template_id: Optional[int] = None
    scheduled_time: Optional[datetime] = None


class EmailCreate(EmailBase):
    pass


class EmailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    user_id: int
    template_id: Optional[int]
    status: EmailStatus
    scheduled_time: Optional[datetime]
    sent_time: Optional[datetime]
    attachment_path: Optional[str]


class EmailSendResponse(EmailResponse):
    message: str
