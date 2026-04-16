from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, ConfigDict


class UserBase(BaseModel):
    name: str
    email: EmailStr


class UserCreate(UserBase):
    # Event monitoring fields
    review_completed: bool = False
    course_completed: bool = False
    offer_status: str = ""
    review_date: Optional[datetime] = None
    onboarding_completed: bool = False
    task_assigned: bool = False

    # Scheduling fields
    timezone: str = "UTC"
    time_slot: Optional[str] = None


class UserUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    review_completed: Optional[bool] = None
    course_completed: Optional[bool] = None
    offer_status: Optional[str] = None
    review_date: Optional[datetime] = None
    onboarding_completed: Optional[bool] = None
    task_assigned: Optional[bool] = None
    timezone: Optional[str] = None
    time_slot: Optional[str] = None


class UserResponse(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: int

    # Event monitoring fields
    review_completed: bool
    course_completed: bool
    offer_status: str
    review_date: Optional[datetime]
    onboarding_completed: bool
    task_assigned: bool

    # Scheduling fields
    timezone: str
    time_slot: Optional[str]

    # Duplication prevention flags
    feedback_sent: bool
    certificate_sent: bool
    offer_sent: bool
    reminder_sent: bool
    first_review_sent: bool
    task_allocation_sent: bool

    # Timestamps
    created_at: Optional[datetime]
    updated_at: Optional[datetime]
