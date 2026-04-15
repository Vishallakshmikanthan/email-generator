from typing import Any, Dict, Optional
from sqlalchemy.orm import Session

from app.models.log import Log


class LogService:
    @staticmethod
    def create_log(
        db: Session,
        email_id: int,
        status: str,
        error_message: Optional[str] = None,
        review_result: Optional[Dict[str, Any]] = None
    ) -> Log:
        db_log = Log(
            email_id=email_id,
            status=status,
            error_message=error_message,
            review_result=review_result
        )
        db.add(db_log)
        db.commit()
        db.refresh(db_log)
        return db_log

    @staticmethod
    def get_logs(db: Session, skip: int = 0, limit: int = 100) -> list[Log]:
        return db.query(Log).order_by(Log.timestamp.desc()).offset(skip).limit(limit).all()

    @staticmethod
    def get_logs_by_email(db: Session, email_id: int) -> list[Log]:
        return db.query(Log).filter(Log.email_id == email_id).order_by(Log.timestamp.desc()).all()
