from datetime import datetime
from typing import Optional, Any, Dict
from pydantic import BaseModel, ConfigDict


class LogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email_id: int
    status: str
    error_message: Optional[str]
    review_result: Optional[Dict[str, Any]]
    timestamp: datetime
