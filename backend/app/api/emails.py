from datetime import datetime
from typing import Optional, List
from fastapi import APIRouter, Depends, status, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.core.database import get_db
from app.models.email import Email, EmailStatus
from app.models.user import User
from app.models.template import Template
from app.schemas.email import EmailCreate, EmailResponse, EmailSendResponse, BulkEmailCreate, EmailMetrics
from app.services.email_service import EmailService
from app.services.template_service import TemplateService
from app.services.review_service import ReviewService
from app.workers.tasks import send_email_task, send_email_sync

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
            try:
                send_email_task.apply_async(args=[db_email.id], countdown=countdown)
                message = f"Email scheduled for {email.scheduled_time.isoformat()}"
            except Exception:
                # Celery not available - send synchronously
                send_email_sync(db_email.id, db)
                message = "Email sent synchronously (Celery unavailable)"
        else:
            # Scheduled time is in the past, send immediately
            try:
                send_email_task.delay(db_email.id)
                message = "Email queued immediately (scheduled time was in the past)"
            except Exception:
                send_email_sync(db_email.id, db)
                message = "Email sent synchronously (Celery unavailable)"
    else:
        # No scheduled time - try Celery first, fallback to sync
        try:
            send_email_task.delay(db_email.id)
            message = "Email queued for immediate sending"
        except Exception:
            # Celery not available - send synchronously
            send_email_sync(db_email.id, db)
            message = "Email sent synchronously (Celery unavailable)"
    
    # Build response
    setattr(db_email, "message", message)
    return db_email


@router.get("/", response_model=list[EmailResponse])
def get_emails(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    return EmailService.get_emails(db, skip=skip, limit=limit)


class BulkEmailSendResponse(BaseModel):
    queued: int
    failed: int
    email_ids: list[int]


@router.post("/bulk", response_model=BulkEmailSendResponse, status_code=status.HTTP_201_CREATED)
def send_bulk_emails(payload: BulkEmailCreate, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """Send emails to multiple users with the same template."""
    queued = 0
    failed = 0
    email_ids = []

    for user_id in payload.user_ids:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            failed += 1
            continue

        db_email = Email(
            user_id=user_id,
            template_id=payload.template_id,
            email_type=payload.email_type,
            status=EmailStatus.PENDING,
            scheduled_time=payload.scheduled_time,
        )
        db.add(db_email)
        db.commit()
        db.refresh(db_email)
        email_ids.append(db_email.id)

        if payload.scheduled_time:
            from datetime import datetime as _dt
            now = _dt.utcnow()
            countdown = max(0, int((payload.scheduled_time - now).total_seconds()))
            if countdown > 0:
                try:
                    send_email_task.apply_async(args=[db_email.id], countdown=countdown)
                except Exception:
                    background_tasks.add_task(send_email_sync, db_email.id)
            else:
                try:
                    send_email_task.delay(db_email.id)
                except Exception:
                    background_tasks.add_task(send_email_sync, db_email.id)
        else:
            try:
                send_email_task.delay(db_email.id)
            except Exception:
                background_tasks.add_task(send_email_sync, db_email.id)

        queued += 1

    return BulkEmailSendResponse(queued=queued, failed=failed, email_ids=email_ids)


# ── Metrics endpoint (must come BEFORE /{email_id} to avoid ambiguity) ───────

@router.get("/metrics", response_model=EmailMetrics)
def get_email_metrics(db: Session = Depends(get_db)):
    """Return aggregate counts for the dashboard."""
    total = db.query(Email).count()
    sent = db.query(Email).filter(Email.status == EmailStatus.SENT).count()
    failed = db.query(Email).filter(Email.status == EmailStatus.FAILED).count()
    pending = db.query(Email).filter(Email.status == EmailStatus.PENDING).count()
    success_rate = round((sent / total * 100), 2) if total > 0 else 0.0
    return EmailMetrics(total=total, sent=sent, failed=failed, pending=pending, success_rate=success_rate)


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


# ── Alias routes so frontend /emails/send and /emails/schedule both work ──

@router.post("/send", response_model=EmailSendResponse, status_code=status.HTTP_201_CREATED)
def send_email_alias(email: EmailCreate, db: Session = Depends(get_db)):
    """Alias for POST /emails/ — immediate dispatch."""
    return create_email(email, db)


@router.post("/schedule", response_model=EmailSendResponse, status_code=status.HTTP_201_CREATED)
def schedule_email_alias(email: EmailCreate, db: Session = Depends(get_db)):
    """Alias for POST /emails/ — scheduled dispatch."""
    return create_email(email, db)


# ── Bulk email endpoint ──────────────────────────────────────────────────────

class BulkEmailResponse(BaseModel):
    queued: int
    failed: int
    email_ids: List[int]


@router.post("/bulk", response_model=BulkEmailResponse, status_code=status.HTTP_201_CREATED)
def send_bulk_emails(bulk: BulkEmailCreate, db: Session = Depends(get_db)):
    """
    Queue emails for multiple users at once.
    Accepts a list of user_ids and a single template_id.
    """
    if not bulk.user_ids:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="user_ids cannot be empty")

    template = db.query(Template).filter(Template.id == bulk.template_id).first()
    if not template:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Template not found")

    queued = 0
    failed = 0
    email_ids: List[int] = []

    for uid in bulk.user_ids:
        user = db.query(User).filter(User.id == uid).first()
        if not user:
            failed += 1
            continue

        db_email = Email(
            user_id=uid,
            template_id=bulk.template_id,
            status=EmailStatus.PENDING,
            scheduled_time=bulk.scheduled_time,
        )
        db.add(db_email)
        db.commit()
        db.refresh(db_email)

        if bulk.scheduled_time:
            now = datetime.utcnow()
            countdown = max(0, int((bulk.scheduled_time - now).total_seconds()))
            try:
                if countdown > 0:
                    send_email_task.apply_async(args=[db_email.id], countdown=countdown)
                else:
                    send_email_task.delay(db_email.id)
            except Exception:
                send_email_sync(db_email.id, db)
        else:
            try:
                send_email_task.delay(db_email.id)
            except Exception:
                send_email_sync(db_email.id, db)

        email_ids.append(db_email.id)
        queued += 1

    return BulkEmailResponse(queued=queued, failed=failed, email_ids=email_ids)

