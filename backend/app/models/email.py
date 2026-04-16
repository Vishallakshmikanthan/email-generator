import enum
from sqlalchemy import Column, Integer, ForeignKey, String, DateTime, Enum, Text
from sqlalchemy.orm import relationship

from app.core.database import Base


class EmailStatus(str, enum.Enum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"


class Email(Base):
    __tablename__ = "emails"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    template_id = Column(Integer, ForeignKey("templates.id", ondelete="SET NULL"), nullable=True, index=True)
    email_type = Column(String(50), nullable=True, index=True)  # One of the 8 email types
    status = Column(Enum(EmailStatus), default=EmailStatus.PENDING, nullable=False, index=True)
    scheduled_time = Column(DateTime, nullable=True, index=True)
    sent_time = Column(DateTime, nullable=True)
    attachment_path = Column(String(500), nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)

    user = relationship("User", back_populates="emails")
    template = relationship("Template", back_populates="emails")
    logs = relationship("Log", back_populates="email", cascade="all, delete-orphan")
