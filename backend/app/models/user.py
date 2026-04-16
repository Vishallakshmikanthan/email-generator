from datetime import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime
from sqlalchemy.orm import relationship

from app.core.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)

    # Event monitoring fields (indexed for Event Engine queries)
    review_completed = Column(Boolean, default=False, nullable=False, index=True)
    course_completed = Column(Boolean, default=False, nullable=False, index=True)
    offer_status = Column(String(50), default="", nullable=False, index=True)
    review_date = Column(DateTime, nullable=True, index=True)
    onboarding_completed = Column(Boolean, default=False, nullable=False, index=True)

    # Scheduling fields
    timezone = Column(String(50), default="UTC", nullable=False)
    time_slot = Column(String(50), nullable=True)

    # Task allocation trigger
    task_assigned = Column(Boolean, default=False, nullable=False, index=True)

    # Duplication prevention flags (indexed for Event Engine queries)
    feedback_sent = Column(Boolean, default=False, nullable=False, index=True)
    certificate_sent = Column(Boolean, default=False, nullable=False, index=True)
    offer_sent = Column(Boolean, default=False, nullable=False, index=True)
    reminder_sent = Column(Boolean, default=False, nullable=False, index=True)
    first_review_sent = Column(Boolean, default=False, nullable=False, index=True)
    task_allocation_sent = Column(Boolean, default=False, nullable=False, index=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    emails = relationship("Email", back_populates="user", cascade="all, delete-orphan")
