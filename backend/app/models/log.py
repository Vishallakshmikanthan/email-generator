from sqlalchemy import Column, Integer, ForeignKey, String, DateTime, JSON
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship

from app.core.database import Base


class Log(Base):
    __tablename__ = "logs"

    id = Column(Integer, primary_key=True, index=True)
    email_id = Column(Integer, ForeignKey("emails.id", ondelete="CASCADE"), nullable=False)
    status = Column(String(50), nullable=False)
    error_message = Column(String(500), nullable=True)
    review_result = Column(JSON, nullable=True)  # Store AI review results
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    email = relationship("Email", back_populates="logs")
