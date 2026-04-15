from datetime import datetime
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail

from app.core.config import get_settings
from app.models.email import Email, EmailStatus
from app.models.user import User
from app.models.template import Template
from app.schemas.email import EmailCreate
from app.services.template_service import TemplateService
from app.services.log_service import LogService

settings = get_settings()


class EmailService:
    @staticmethod
    def send_email(to_email: str, subject: str, content: str) -> bool:
        if not settings.sendgrid_api_key:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="SendGrid API key not configured"
            )
        
        message = Mail(
            from_email=settings.sendgrid_from_email,
            to_emails=to_email,
            subject=subject,
            html_content=content
        )
        
        try:
            sg = SendGridAPIClient(settings.sendgrid_api_key)
            response = sg.send(message)
            return response.status_code in [200, 201, 202]
        except Exception:
            return False

    @staticmethod
    def _build_template_data(user: User) -> dict:
        return {
            "name": user.name,
            "email": user.email,
            "date": datetime.now().strftime("%Y-%m-%d"),
            "review_date": datetime.now().strftime("%B %d, %Y"),
            "feedback": "Your feedback is valuable to us."
        }

    @staticmethod
    def create_and_send_email(db: Session, email_data: EmailCreate) -> Email:
        user = db.query(User).filter(User.id == email_data.user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        
        template = None
        if email_data.template_id:
            template = db.query(Template).filter(Template.id == email_data.template_id).first()
            if not template:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Template not found"
                )
        
        db_email = Email(
            user_id=email_data.user_id,
            template_id=email_data.template_id,
            status=EmailStatus.PENDING,
            scheduled_time=email_data.scheduled_time
        )
        db.add(db_email)
        db.commit()
        db.refresh(db_email)
        
        subject = template.subject if template else "Notification"
        template_body = template.body if template else "Hello {{name}}, this is a notification."
        
        template_data = EmailService._build_template_data(user)
        rendered_content = TemplateService.render_template(template_body, template_data)
        
        try:
            success = EmailService.send_email(user.email, subject, rendered_content)
            
            if success:
                db_email.status = EmailStatus.SENT
                db_email.sent_time = datetime.utcnow()
                LogService.create_log(db, db_email.id, "sent")
                message = "Email sent successfully"
            else:
                db_email.status = EmailStatus.FAILED
                LogService.create_log(db, db_email.id, "failed", "SendGrid API error")
                message = "Failed to send email"
            
            db.commit()
            db.refresh(db_email)
            
        except HTTPException:
            db_email.status = EmailStatus.FAILED
            LogService.create_log(db, db_email.id, "failed", "SendGrid configuration error")
            db.commit()
            db.refresh(db_email)
            message = "Email service not configured"
        except Exception as e:
            db_email.status = EmailStatus.FAILED
            LogService.create_log(db, db_email.id, "failed", str(e))
            db.commit()
            db.refresh(db_email)
            message = "Failed to send email"
        
        setattr(db_email, "message", message)
        return db_email

    @staticmethod
    def get_emails(db: Session, skip: int = 0, limit: int = 100) -> list[Email]:
        return db.query(Email).offset(skip).limit(limit).all()

    @staticmethod
    def get_email_by_id(db: Session, email_id: int) -> Email | None:
        return db.query(Email).filter(Email.id == email_id).first()
