from datetime import datetime
from fastapi import APIRouter, Depends, status, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.core.database import get_db
from app.models.email import Email, EmailStatus
from app.models.user import User
from app.models.template import Template
from app.schemas.email import EmailCreate, EmailResponse, EmailSendResponse
from app.services.email_service import EmailService
from app.services.template_service import TemplateService
from app.services.review_service import ReviewService
from app.workers.tasks import send_email_task

router = APIRouter(prefix="/emails", tags=["Emails"])


class ReviewPreviewRequest(BaseModel):
    template_id: int
    user_id: int


class ReviewPreviewResponse(BaseModel):
    status: str
    score: int
    issues: list[str]
    suggestions: list[str]
    ai_reviewed: bool
    rendered_content: str
    subject: str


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
        raise HTTPException(status_code=404, detail="Email not found")
    return email


@router.post("/review", response_model=ReviewPreviewResponse)
def preview_review(request: ReviewPreviewRequest, db: Session = Depends(get_db)):
    """
    Preview the AI review for an email without sending it.
    Renders the template and runs quality checks.
    """
    # Fetch user
    user = db.query(User).filter(User.id == request.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Fetch template
    template = db.query(Template).filter(Template.id == request.template_id).first()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")

    # Render template
    subject = template.subject
    template_data = EmailService._build_template_data(user, template)
    rendered_content = TemplateService.render_template(template.body, template_data)

    # Run review
    review_result = ReviewService.review_email(rendered_content, subject)

    return ReviewPreviewResponse(
        status=review_result.status,
        score=review_result.score,
        issues=review_result.issues,
        suggestions=review_result.suggestions,
        ai_reviewed=review_result.ai_reviewed,
        rendered_content=rendered_content,
        subject=subject
    )
