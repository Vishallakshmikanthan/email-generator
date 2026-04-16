"""
Celery tasks for background email processing.
"""
import logging
from datetime import datetime
from celery import Task
from celery.exceptions import MaxRetriesExceededError
from sqlalchemy.orm import Session

from app.workers.celery_app import celery_app
from app.core.database import SessionLocal
from app.core.config import get_settings
from app.models.email import Email, EmailStatus
from app.models.user import User
from app.models.template import Template
from app.services.email_service import EmailService
from app.services.email_service import PDF_ATTACHMENT_TYPES
from app.services.template_service import TemplateService
from app.services.log_service import LogService
from app.services.review_service import ReviewService
from app.services.event_engine import process_events

settings = get_settings()
logger = logging.getLogger(__name__)


def get_db_session() -> Session:
    """Create a new database session for Celery tasks."""
    db = SessionLocal()
    try:
        return db
    except Exception:
        db.close()
        raise


class DatabaseTask(Task):
    """Base task class that handles database session lifecycle."""
    
    def __call__(self, *args, **kwargs):
        """Override call to inject database session."""
        db = get_db_session()
        try:
            return self.run(db, *args, **kwargs)
        finally:
            db.close()


@celery_app.task(
    bind=True,
    base=DatabaseTask,
    max_retries=3,
    default_retry_delay=60,  # 1 minute initial delay
    retry_backoff=True,  # Exponential backoff
    retry_backoff_max=600,  # Max 10 minutes between retries
    retry_jitter=True,  # Add randomness to prevent thundering herd
)
def send_email_task(self, db: Session, email_id: int):
    """
    Background task to send an email.
    
    Args:
        db: Database session (injected by DatabaseTask)
        email_id: ID of the email to send
    
    Retries:
        - Up to 3 retries
        - Exponential backoff: 1min, 2min, 4min...
        - Max 10 minutes between retries
    """
    logger.info(f"Starting email task for email_id={email_id}")
    
    try:
        # Step 1: Fetch email record
        db_email = db.query(Email).filter(Email.id == email_id).first()
        if not db_email:
            logger.error(f"Email {email_id} not found")
            raise ValueError(f"Email {email_id} not found")
        
        # Skip if already sent
        if db_email.status == EmailStatus.SENT:
            logger.info(f"Email {email_id} already sent, skipping")
            return {"status": "skipped", "reason": "already_sent"}
        
        # Step 2: Fetch user and template
        user = db.query(User).filter(User.id == db_email.user_id).first()
        if not user:
            logger.error(f"User not found for email {email_id}")
            db_email.status = EmailStatus.FAILED
            LogService.create_log(db, db_email.id, "failed", "User not found")
            db.commit()
            raise ValueError(f"User not found for email {email_id}")
        
        template = None
        if db_email.template_id:
            template = db.query(Template).filter(Template.id == db_email.template_id).first()
            if not template:
                logger.warning(f"Template {db_email.template_id} not found for email {email_id}")
        
        # Step 3: Render template
        subject = template.subject if template else "Notification"
        template_body = template.body if template else "Hello {{name}}, this is a notification."
        
        template_data = EmailService._build_template_data(user, template)
        rendered_content = TemplateService.render_template(template_body, template_data)

        # Step 3.5: AI Content Review
        logger.info(f"Reviewing email content for email_id={email_id}")
        review_result = ReviewService.review_email(rendered_content, subject)

        if review_result.status == "needs_improvement":
            logger.warning(f"Email {email_id} failed review: {review_result.issues}")
            db_email.status = EmailStatus.FAILED

            # Create detailed log with review results
            review_details = {
                "score": review_result.score,
                "issues": review_result.issues,
                "suggestions": review_result.suggestions,
                "ai_reviewed": review_result.ai_reviewed
            }
            LogService.create_log(
                db, db_email.id, "failed",
                f"Content review failed: {'; '.join(review_result.issues)}",
                review_result=review_details
            )
            db.commit()

            return {
                "status": "rejected",
                "email_id": email_id,
                "reason": "content_review_failed",
                "review_result": review_result.to_dict()
            }

        logger.info(f"Email {email_id} passed review with score {review_result.score}")

        # Step 4: Generate PDF if needed
        attachment_path = None
        pdf_generated = False
        
        if template and template.type in PDF_ATTACHMENT_TYPES:
            logger.info(f"Generating PDF for template type: {template.type}")
            attachment_path = EmailService._generate_attachment_if_needed(template, template_data)
            if attachment_path:
                pdf_generated = True
                db_email.attachment_path = attachment_path
                db.commit()
                logger.info(f"PDF generated: {attachment_path}")
            else:
                logger.warning(f"PDF generation failed for template type: {template.type}")
                LogService.create_log(
                    db, db_email.id, "warning",
                    f"PDF generation failed for template type: {template.type}"
                )
        
        # Step 5: Send email
        logger.info(f"Sending email to {user.email}")
        success = EmailService.send_email(user.email, subject, rendered_content, attachment_path)
        
        # Step 6: Update database
        if success:
            db_email.status = EmailStatus.SENT
            db_email.sent_time = datetime.utcnow()
            db_email.attachment_path = attachment_path
            
            # Step 7: Create log entry
            log_message = "Email sent successfully"
            if pdf_generated:
                log_message += f" with attachment"
            LogService.create_log(db, db_email.id, "sent")
            
            db.commit()
            logger.info(f"Email {email_id} sent successfully")
            
            return {
                "status": "sent",
                "email_id": email_id,
                "pdf_attached": pdf_generated,
                "attachment_path": attachment_path
            }
        else:
            # Email failed - will trigger retry
            logger.error(f"Email {email_id} failed to send via SendGrid")
            raise Exception("SendGrid API returned failure")
            
    except Exception as exc:
        logger.error(f"Error processing email {email_id}: {str(exc)}")
        
        # Update status to failed (will be retried)
        try:
            db_email = db.query(Email).filter(Email.id == email_id).first()
            if db_email:
                db_email.status = EmailStatus.FAILED
                LogService.create_log(db, db_email.id, "failed", str(exc))
                db.commit()
        except Exception as db_err:
            logger.error(f"Failed to update email status: {str(db_err)}")
        
        # Retry with exponential backoff
        try:
            countdown = 60 * (2 ** self.request.retries)  # 1min, 2min, 4min
            logger.info(f"Retrying email {email_id} in {countdown} seconds (attempt {self.request.retries + 1}/3)")
            self.retry(countdown=countdown, exc=exc)
        except MaxRetriesExceededError:
            logger.error(f"Max retries exceeded for email {email_id}")
            return {
                "status": "failed",
                "email_id": email_id,
                "error": str(exc),
                "retries_exhausted": True
            }


@celery_app.task(bind=True, base=DatabaseTask)
def send_weekly_schedule_emails(self, db: Session):
    """
    Periodic task to send weekly schedule emails to all users.
    Runs every Sunday (configured in celery_app.py beat_schedule).
    
    This task:
    1. Finds users with "weekly_schedule" template subscriptions
    2. Creates email records for each user
    3. Queues individual send tasks
    """
    logger.info("Starting weekly schedule email task")
    
    try:
        # Find the weekly schedule template
        template = db.query(Template).filter(Template.type == "weekly_schedule").first()
        
        if not template:
            logger.warning("No weekly_schedule template found, skipping weekly emails")
            return {"status": "skipped", "reason": "no_template"}
        
        # Get all active users
        users = db.query(User).all()
        
        if not users:
            logger.info("No users found for weekly schedule emails")
            return {"status": "skipped", "reason": "no_users"}
        
        queued_count = 0
        
        for user in users:
            # Create email record
            db_email = Email(
                user_id=user.id,
                template_id=template.id,
                status=EmailStatus.PENDING,
                scheduled_time=None  # Send immediately when worker picks it up
            )
            db.add(db_email)
            db.commit()
            db.refresh(db_email)
            
            # Queue the send task
            send_email_task.delay(db_email.id)
            queued_count += 1
            
            logger.info(f"Queued weekly schedule email for user {user.id} (email_id={db_email.id})")
        
        logger.info(f"Weekly schedule: Queued {queued_count} emails")
        
        return {
            "status": "queued",
            "template_id": template.id,
            "users_count": len(users),
            "queued_count": queued_count
        }
        
    except Exception as exc:
        logger.error(f"Error in weekly schedule task: {str(exc)}")
        # Don't retry periodic tasks - they'll run again next cycle
        return {
            "status": "error",
            "error": str(exc)
        }


def send_email_sync(email_id: int, db: Session = None):
    """
    Synchronous email sending for when Celery is unavailable.
    Can be called directly without task queue.
    """
    from app.core.database import SessionLocal
    
    if db is None:
        db = SessionLocal()
        should_close = True
    else:
        should_close = False
    
    try:
        logger.info(f"Sync email sending for email_id={email_id}")
        
        # Fetch email record
        db_email = db.query(Email).filter(Email.id == email_id).first()
        if not db_email:
            logger.error(f"Email {email_id} not found")
            return {"status": "error", "error": f"Email {email_id} not found"}
        
        if db_email.status == EmailStatus.SENT:
            logger.info(f"Email {email_id} already sent")
            return {"status": "already_sent"}
        
        # Fetch user and template
        user = db.query(User).filter(User.id == db_email.user_id).first()
        template = db.query(Template).filter(Template.id == db_email.template_id).first()
        
        if not user or not template:
            error_msg = f"Missing user ({db_email.user_id}) or template ({db_email.template_id})"
            logger.error(error_msg)
            db_email.status = EmailStatus.FAILED
            db.commit()
            LogService.create_log(db, db_email.id, "FAILED", error_message=error_msg)
            return {"status": "error", "error": error_msg}
        
        # Run review check
        review_result = ReviewService.review_email(template.body, template.subject)
        
        if review_result.status == "REJECTED":
            logger.warning(f"Email {email_id} rejected by review")
            db_email.status = EmailStatus.REJECTED
            db.commit()
            LogService.create_log(
                db, db_email.id, "REJECTED",
                review_result=review_result.to_dict(),
                error_message="Email rejected by automated review"
            )
            return {"status": "rejected"}
        
        # Attempt to send
        success, error_message = EmailService.send_email_via_sendgrid(db_email, user, template)
        
        if success:
            db_email.status = EmailStatus.SENT
            db_email.sent_at = datetime.utcnow()
            db.commit()
            LogService.create_log(
                db, db_email.id, "SENT",
                review_result=review_result.to_dict()
            )
            logger.info(f"Email {email_id} sent successfully (sync)")
            return {"status": "sent"}
        else:
            db_email.status = EmailStatus.FAILED
            db.commit()
            LogService.create_log(
                db, db_email.id, "FAILED",
                review_result=review_result.to_dict(),
                error_message=error_message
            )
            logger.error(f"Email {email_id} failed: {error_message}")
            return {"status": "failed", "error": error_message}
            
    except Exception as exc:
        logger.error(f"Sync email error for {email_id}: {str(exc)}")
        try:
            if db_email:
                db_email.status = EmailStatus.FAILED
                db.commit()
                LogService.create_log(db, db_email.id, "FAILED", error_message=str(exc))
        except:
            pass
        return {"status": "error", "error": str(exc)}
    finally:
        if should_close:
            db.close()


def process_scheduled_emails(self, db: Session):
    """
    Task to process emails that are scheduled for a specific time.
    Can be called periodically to check for pending scheduled emails.
    """
    logger.info("Processing scheduled emails")
    
    try:
        now = datetime.utcnow()
        
        # Find pending emails with scheduled_time <= now
        scheduled_emails = db.query(Email).filter(
            Email.status == EmailStatus.PENDING,
            Email.scheduled_time <= now
        ).all()
        
        queued_count = 0
        
        for db_email in scheduled_emails:
            # Queue each scheduled email
            send_email_task.delay(db_email.id)
            queued_count += 1
            logger.info(f"Queued scheduled email {db_email.id} for immediate sending")
        
        logger.info(f"Processed {queued_count} scheduled emails")
        
        return {
            "status": "processed",
            "queued_count": queued_count,
            "checked_at": now.isoformat()
        }
        
    except Exception as exc:
        logger.error(f"Error processing scheduled emails: {str(exc)}")
        return {
            "status": "error",
            "error": str(exc)
        }


@celery_app.task(bind=True, base=DatabaseTask)
def process_events_task(self, db: Session):
    """
    Periodic task to process Event Engine rules and trigger automated emails.
    Runs every 5 minutes via Celery Beat.

    This task:
    1. Fetches all users from database
    2. Checks event conditions (review_completed, course_completed, etc.)
    3. Creates email records for triggered events
    4. Queues individual send tasks
    5. Updates user flags to prevent duplicate emails

    Rules:
    - review_completed=true -> send review_feedback email
    - course_completed=true -> send certificate email
    - offer_status="confirmed" -> send offer_letter email
    - review_date is tomorrow -> send review_reminder email
    """
    logger.info("Starting Event Engine processing task")

    try:
        result = process_events(db)

        if result["status"] == "success":
            logger.info(
                f"Event Engine: Processed {result['users_processed']} users, "
                f"queued {result['emails_queued']} emails, "
                f"skipped {result['skipped']}, errors={result['errors']}"
            )
        else:
            logger.error(f"Event Engine: Processing failed - {result.get('error', 'Unknown error')}")

        return result

    except Exception as exc:
        logger.error(f"Error in Event Engine task: {str(exc)}")
        # Don't retry periodic tasks - they'll run again next cycle
        return {
            "status": "error",
            "error": str(exc),
            "timestamp": datetime.utcnow().isoformat()
        }
