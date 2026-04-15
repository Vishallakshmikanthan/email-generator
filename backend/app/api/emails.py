from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.email import EmailCreate, EmailResponse, EmailSendResponse
from app.services.email_service import EmailService

router = APIRouter(prefix="/emails", tags=["Emails"])


@router.post("/", response_model=EmailSendResponse, status_code=status.HTTP_201_CREATED)
def create_email(email: EmailCreate, db: Session = Depends(get_db)):
    return EmailService.create_and_send_email(db, email)


@router.get("/", response_model=list[EmailResponse])
def get_emails(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return EmailService.get_emails(db, skip=skip, limit=limit)
