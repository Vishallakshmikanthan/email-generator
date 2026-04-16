import base64
import logging
import os
from datetime import datetime
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail, Attachment, FileContent, FileName, FileType, Disposition

from app.core.config import get_settings

logger = logging.getLogger(__name__)
from app.models.email import Email, EmailStatus
from app.models.user import User
from app.models.template import Template
from app.schemas.email import EmailCreate
from app.services.template_service import TemplateService
from app.services.log_service import LogService
from app.services.pdf_service import PDFService

settings = get_settings()

# Mapping of template types to PDF generators
# These template types will automatically generate PDF attachments
PDF_ATTACHMENT_TYPES = {
    "offer_letter": "generate_offer_letter",
    "certificate": "generate_certificate",
    "task": "generate_task_pdf",
    "task_allocation": "generate_task_pdf",  # Alias for task
    "invoice": "generate_invoice",
    "receipt": "generate_receipt",
    "appraisal": "generate_appraisal",
    "meeting_notes": "generate_meeting_notes"
}


class EmailService:
    @staticmethod
    def send_email(to_email: str, subject: str, content: str, attachment_path: str | None = None) -> bool:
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

        # Add attachment if provided and exists
        if attachment_path and os.path.exists(attachment_path):
            try:
                with open(attachment_path, 'rb') as f:
                    file_data = f.read()

                encoded_file = base64.b64encode(file_data).decode()

                attachment = Attachment(
                    file_content=FileContent(encoded_file),
                    file_name=FileName(os.path.basename(attachment_path)),
                    file_type=FileType('application/pdf'),
                    disposition=Disposition('attachment')
                )
                message.add_attachment(attachment)
            except Exception:
                # If attachment fails, continue without it
                pass

        # Demo mode - simulate sending without actually sending
        if settings.demo_mode:
            logger.info(f"DEMO MODE: Simulated email to {to_email} with subject: {subject}")
            return True

        try:
            sg = SendGridAPIClient(settings.sendgrid_api_key)
            response = sg.send(message)
            logger.info(f"SendGrid response: {response.status_code}")
            return response.status_code in [200, 201, 202]
        except Exception as e:
            logger.error(f"SendGrid send failed: {str(e)}")
            if hasattr(e, 'body'):
                logger.error(f"SendGrid error body: {e.body}")
            return False

    @staticmethod
    def send_email_via_sendgrid(email: Email, user: User, template: Template | None = None) -> tuple[bool, str | None]:
        """
        Send email via SendGrid for a specific email record.
        Returns (success, error_message).
        """
        logger.info(f"send_email_via_sendgrid called for user {user.email}, template {template.type if template else 'None'}")
        logger.info(f"Demo mode: {settings.demo_mode}, API key present: {bool(settings.sendgrid_api_key)}")
        
        if not settings.sendgrid_api_key:
            logger.error("SendGrid API key not configured")
            return False, "SendGrid API key not configured"

        # Build template data
        template_data = EmailService._build_template_data(user, template)
        
        # Render content
        content = template.body if template else "No content"
        if template:
            content = TemplateService.render_template(template.body, template_data)
        
        subject = template.subject if template else "No subject"
        subject = TemplateService.render_template(subject, template_data)

        # Generate attachment if needed
        attachment_path = None
        if template:
            attachment_path = EmailService._generate_attachment_if_needed(template, template_data)

        # Send the email
        try:
            success = EmailService.send_email(user.email, subject, content, attachment_path)
        except HTTPException as he:
            return False, f"SendGrid error: {he.detail}"
        except Exception as e:
            return False, f"SendGrid error: {str(e)}"
        
        # Clean up attachment file
        if attachment_path and os.path.exists(attachment_path):
            try:
                os.remove(attachment_path)
            except:
                pass
        
        if success:
            return True, None
        return False, "Failed to send via SendGrid - check logs for details"

    @staticmethod
    def _build_template_data(user: User, template: Template | None = None) -> dict:
        """Build template data with user info and template-specific fields."""
        data = {
            "name": user.name,
            "email": user.email,
            "date": datetime.now().strftime("%Y-%m-%d"),
            "review_date": datetime.now().strftime("%B %d, %Y"),
            "feedback": "Your feedback is valuable to us."
        }

        # Add template-specific data based on template type
        if template:
            if template.type == "offer_letter":
                data["position"] = "Software Engineer"
                data["start_date"] = datetime.now().strftime("%B %d, %Y")
            elif template.type == "certificate":
                data["course"] = "Professional Development Program"
                data["completion_date"] = datetime.now().strftime("%B %d, %Y")
            elif template.type == "task":
                data["task"] = "Assigned Project"
                data["deadline"] = datetime.now().strftime("%B %d, %Y")
            elif template.type == "invoice":
                data["amount"] = "$1,000.00"
                data["invoice_number"] = "INV-001"
            elif template.type == "receipt":
                data["amount"] = "$1,000.00"
                data["transaction_id"] = "TXN-001"
            elif template.type == "appraisal":
                data["position"] = "Software Engineer"
                data["review_period"] = "2024"
            elif template.type == "meeting_notes":
                data["meeting_title"] = "Team Sync"
                data["date"] = datetime.now().strftime("%B %d, %Y")
            elif template.type == "welcome":
                data["company_name"] = "MailFlow"
                data["login_url"] = "https://app.example.com/login"
            elif template.type == "notification":
                data["notification_type"] = "Update"
                data["action_required"] = "Please review"
            elif template.type == "reminder":
                data["event_name"] = "Meeting"
                data["event_time"] = "2:00 PM"
            elif template.type == "newsletter":
                data["month"] = datetime.now().strftime("%B %Y")
                data["highlights"] = "New features and updates"
            elif template.type == "feedback_request":
                data["service_name"] = "our service"
                data["survey_url"] = "https://survey.example.com"

        return data

    @staticmethod
    def _generate_attachment_if_needed(template: Template | None, user_data: dict) -> str | None:
        """
        Generate PDF attachment based on template type.
        Returns the file path if generated, None otherwise.
        """
        if not template:
            return None

        template_type = template.type.lower()
        generator_method = PDF_ATTACHMENT_TYPES.get(template_type)

        if not generator_method:
            return None

        try:
            # Get the generator method from PDFService
            generator = getattr(PDFService, generator_method)
            filepath = generator(user_data)
            return filepath
        except Exception:
            # PDF generation failed - log will be created in caller
            return None

    @staticmethod
    def create_and_send_email(db: Session, email_data: EmailCreate) -> Email:
        # Step 1: Fetch user and template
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

        # Create email record
        db_email = Email(
            user_id=email_data.user_id,
            template_id=email_data.template_id,
            status=EmailStatus.PENDING,
            scheduled_time=email_data.scheduled_time
        )
        db.add(db_email)
        db.commit()
        db.refresh(db_email)

        # Step 2: Prepare template content
        subject = template.subject if template else "Notification"
        template_body = template.body if template else "Hello {{name}}, this is a notification."

        template_data = EmailService._build_template_data(user, template)
        rendered_content = TemplateService.render_template(template_body, template_data)

        # Step 3 & 4: Generate PDF attachment if needed
        attachment_path = None
        pdf_generated = False

        if template and template.type in PDF_ATTACHMENT_TYPES:
            attachment_path = EmailService._generate_attachment_if_needed(template, template_data)
            if attachment_path:
                pdf_generated = True
                db_email.attachment_path = attachment_path
                db.commit()
            else:
                # PDF generation failed - log warning but continue
                LogService.create_log(
                    db, db_email.id, "warning",
                    f"PDF generation failed for template type: {template.type}"
                )

        # Step 5: Send email (with or without attachment)
        try:
            success = EmailService.send_email(user.email, subject, rendered_content, attachment_path)

            # Step 6: Update database based on result
            if success:
                db_email.status = EmailStatus.SENT
                db_email.sent_time = datetime.utcnow()
                db_email.attachment_path = attachment_path  # Store path (may be None)

                # Step 7: Create log entry
                log_message = "Email sent successfully"
                if pdf_generated:
                    log_message += f" with attachment: {os.path.basename(attachment_path)}"
                LogService.create_log(db, db_email.id, "sent")

                message = "Email sent successfully"
                if pdf_generated:
                    message += " with PDF attachment"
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
