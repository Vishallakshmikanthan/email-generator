"""
Autonomous Event Engine for Email Automation System.

Monitors database changes and automatically triggers emails based on rules.
Runs via Celery Beat every 5 minutes - no API calls required.
"""
import logging
from datetime import datetime, timedelta
from typing import List, Tuple, Optional

from sqlalchemy.orm import Session

from app.models.user import User
from app.models.email import Email, EmailStatus
from app.models.template import Template

logger = logging.getLogger(__name__)


# Email type to template type mapping (All 8 email types)
EMAIL_TEMPLATE_MAP = {
    "review_feedback": "feedback_request",      # 1. Review Feedback Mail
    "certificate": "certificate",               # 2. Certificate Mail
    "offer_letter": "offer_letter",           # 3. Offer Letter Mail
    "review_reminder": "reminder",              # 4. Review Reminder Mail
    "first_review": "first_review",           # 5. First Review Mail
    "weekly_schedule": "weekly_schedule",       # 6. Weekly Schedule Mail
    "task_allocation": "task",                # 7. Task Allocation Mail
    "hold": "hold",                             # 8. Hold Mail (bulk supported)
}


class EventEngine:
    """
    Event Engine that monitors user fields and triggers automated emails.
    """

    def __init__(self, db: Session):
        self.db = db
        self.processed_count = 0
        self.skipped_count = 0
        self.error_count = 0

    def process_events(self) -> dict:
        """
        Main entry point - process all event rules and trigger emails.

        Returns:
            dict: Summary of processing results
        """
        logger.info("EventEngine: Starting event processing cycle")

        self.processed_count = 0
        self.skipped_count = 0
        self.error_count = 0

        try:
            # Fetch all users
            users = self.db.query(User).all()
            logger.info(f"EventEngine: Processing {len(users)} users")

            for user in users:
                try:
                    self._process_user_events(user)
                except Exception as e:
                    logger.error(f"EventEngine: Error processing user {user.id}: {str(e)}")
                    self.error_count += 1

            self.db.commit()
            logger.info(
                f"EventEngine: Cycle complete - "
                f"processed={self.processed_count}, skipped={self.skipped_count}, errors={self.error_count}"
            )

            return {
                "status": "success",
                "users_processed": len(users),
                "emails_queued": self.processed_count,
                "skipped": self.skipped_count,
                "errors": self.error_count,
                "timestamp": datetime.utcnow().isoformat(),
            }

        except Exception as e:
            logger.error(f"EventEngine: Critical error in process_events: {str(e)}")
            self.db.rollback()
            return {
                "status": "error",
                "error": str(e),
                "timestamp": datetime.utcnow().isoformat(),
            }

    def _process_user_events(self, user: User) -> None:
        """
        Process all event rules for a single user.

        Rules:
        1. IF review_completed == true AND feedback_sent == false -> send review_feedback email
        2. IF course_completed == true AND certificate_sent == false -> send certificate email
        3. IF offer_status == "confirmed" AND offer_sent == false -> send offer_letter email
        4. IF review_date - current_date == 1 day AND reminder_sent == false -> send review_reminder email
        5. IF onboarding_completed == true AND first_review_sent == false -> send first_review email
        6. IF task_assigned == true AND task_allocation_sent == false -> send task_allocation email
        7. IF offer_status == "hold" -> (bulk hold mail handled via bulk send API)
        """
        # Rule 1: Review completed -> Feedback email
        if user.review_completed and not user.feedback_sent:
            self._queue_email(user, "review_feedback", "feedback_sent")

        # Rule 2: Course completed -> Certificate email
        if user.course_completed and not user.certificate_sent:
            self._queue_email(user, "certificate", "certificate_sent")

        # Rule 3: Offer confirmed -> Offer letter email
        if user.offer_status.lower() == "confirmed" and not user.offer_sent:
            self._queue_email(user, "offer_letter", "offer_sent")

        # Rule 4: Review date is tomorrow -> Reminder email
        if self._is_reminder_due(user) and not user.reminder_sent:
            self._queue_email(user, "review_reminder", "reminder_sent")

        # Rule 5: Onboarding completed -> First review email
        if user.onboarding_completed and not user.first_review_sent:
            self._queue_email(user, "first_review", "first_review_sent")

        # Rule 6: Task assigned -> Task allocation email (with PDF attachment)
        if user.task_assigned and not user.task_allocation_sent:
            self._queue_email(user, "task_allocation", "task_allocation_sent")

    def _is_reminder_due(self, user: User) -> bool:
        """
        Check if review reminder should be sent (review_date is exactly 1 day away).

        Returns:
            bool: True if reminder should be sent
        """
        if not user.review_date:
            return False

        now = datetime.utcnow()
        tomorrow = now + timedelta(days=1)

        # Check if review_date is tomorrow (same year, month, day)
        return (
            user.review_date.year == tomorrow.year
            and user.review_date.month == tomorrow.month
            and user.review_date.day == tomorrow.day
        )

    def _queue_email(
        self, user: User, email_type: str, flag_field: str
    ) -> Optional[Email]:
        """
        Create email record and queue it for sending.

        Args:
            user: User to send email to
            email_type: Type of email to send
            flag_field: User field to update after sending (e.g., "feedback_sent")

        Returns:
            Email record if created, None otherwise
        """
        try:
            # Find appropriate template
            template_type = EMAIL_TEMPLATE_MAP.get(email_type)
            if not template_type:
                logger.error(f"EventEngine: Unknown email type: {email_type}")
                return None

            template = (
                self.db.query(Template)
                .filter(Template.type == template_type)
                .first()
            )

            if not template:
                logger.warning(
                    f"EventEngine: Template not found for type '{template_type}', "
                    f"skipping {email_type} email for user {user.id}"
                )
                self.skipped_count += 1
                return None

            # Check if a pending/sent email already exists for this user and type
            existing_email = (
                self.db.query(Email)
                .filter(
                    Email.user_id == user.id,
                    Email.template_id == template.id,
                    Email.email_type == email_type,
                    Email.status.in_([EmailStatus.PENDING, EmailStatus.SENT]),
                )
                .first()
            )

            if existing_email:
                logger.info(
                    f"EventEngine: Email already exists for user {user.id}, type {email_type}, "
                    f"status={existing_email.status}"
                )
                # Update the flag to prevent future checks
                self._update_sent_flag(user, flag_field)
                self.skipped_count += 1
                return None

            # Create email record
            email = Email(
                user_id=user.id,
                template_id=template.id,
                email_type=email_type,
                status=EmailStatus.PENDING,
                scheduled_time=None,  # Send immediately
            )
            self.db.add(email)
            self.db.flush()  # Get the ID without committing

            # Update user's sent flag immediately to prevent duplicates
            self._update_sent_flag(user, flag_field)

            # Note: Commit happens at the end of process_events() cycle
            # This batch approach is more efficient than committing per email

            # Queue the email for sending (import here to avoid circular import)
            from app.workers.tasks import send_email_task
            send_email_task.delay(email.id)

            logger.info(
                f"EventEngine: Queued {email_type} email for user {user.id} "
                f"(email_id={email.id})"
            )
            self.processed_count += 1

            return email

        except Exception as e:
            logger.error(
                f"EventEngine: Failed to queue {email_type} email for user {user.id}: {str(e)}"
            )
            self.error_count += 1
            return None

    def _update_sent_flag(self, user: User, flag_field: str) -> None:
        """
        Update the user's sent flag to prevent duplicate emails.

        Args:
            user: User to update
            flag_field: Field name to set to True
        """
        if hasattr(user, flag_field):
            setattr(user, flag_field, True)
            logger.debug(f"EventEngine: Updated {flag_field}=True for user {user.id}")
        else:
            logger.warning(f"EventEngine: Invalid flag field '{flag_field}' for user {user.id}")


def process_events(db: Session) -> dict:
    """
    Standalone function to process all events.
    Called by Celery Beat task.

    Args:
        db: Database session

    Returns:
        dict: Processing results summary
    """
    engine = EventEngine(db)
    return engine.process_events()
