from datetime import datetime
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.email import Email, EmailStatus
from app.schemas.email import EmailCreate, EmailResponse, EmailSendResponse
from app.services.email_service import EmailService
from app.workers.tasks import send_email_task

router = APIRouter(prefix="/emails", tags=["Emails"])


@router.post("/", response_model=EmailSendResponse, status_code=status.HTTP_201_CREATED)
def create_email(email: EmailCreate, db: Session = Depends(get_db)):
    """
    Create and queue an email for sending.
    
    - If scheduled_time is provided → queues with delay (ETA)
    - If no scheduled_time → queues immediately
    """
    # Create email record with PENDING status
    db_email = Email(
        user_id=email.user_id,
        template_id=email.template_id,
        status=EmailStatus.PENDING,
        scheduled_time=email.scheduled_time
    )
    db.add(db_email)
    db.commit()
    db.refresh(db_email)
    
    # Determine when to send
    if email.scheduled_time:
        # Calculate countdown in seconds from now to scheduled_time
        now = datetime.utcnow()
        countdown = max(0, int((email.scheduled_time - now).total_seconds()))
        
        # Queue with ETA/countdown
        if countdown > 0:
            send_email_task.apply_async(args=[db_email.id], countdown=countdown)
            message = f"Email scheduled for {email.scheduled_time.isoformat()}"
        else:
            # Scheduled time is in the past, send immediately
            send_email_task.delay(db_email.id)
            message = "Email queued immediately (scheduled time was in the past)"
    else:
        # No scheduled time - queue immediately
        send_email_task.delay(db_email.id)
        message = "Email queued for immediate sending"
    
    # Build response
    setattr(db_email, "message", message)
    return db_email


@router.get("/", response_model=list[EmailResponse])
def get_emails(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return EmailService.get_emails(db, skip=skip, limit=limit)


@router.get("/{email_id}", response_model=EmailResponse)
def get_email(email_id: int, db: Session = Depends(get_db)):
    email = EmailService.get_email_by_id(db, email_id)
    if not email:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Email not found")
    return email
