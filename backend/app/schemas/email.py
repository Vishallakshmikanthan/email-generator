from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict

from app.models.email import EmailStatus


class EmailBase(BaseModel):
    user_id: int
    template_id: Optional[int] = None
    scheduled_time: Optional[datetime] = None
    email_type: Optional[str] = None


class EmailCreate(EmailBase):
    pass


class BulkEmailCreate(BaseModel):
    user_ids: List[int]
    template_id: int
    scheduled_time: Optional[datetime] = None
    email_type: Optional[str] = None


class EmailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    template_id: Optional[int]
    email_type: Optional[str]
    status: EmailStatus
    scheduled_time: Optional[datetime]
    sent_time: Optional[datetime]
    attachment_path: Optional[str]
    retry_count: int = 0


class EmailSendResponse(EmailResponse):
    message: str


class EmailMetrics(BaseModel):
    total: int
    sent: int
    failed: int
    pending: int
    success_rate: float
