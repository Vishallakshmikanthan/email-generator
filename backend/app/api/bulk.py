"""
Bulk Upload API Routes

Supports CSV upload for bulk user import and automatic email triggering.
"""
import csv
import io
import logging
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status, BackgroundTasks
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.models.template import Template
from app.models.email import Email, EmailStatus
from app.services.event_engine import EventEngine
from app.workers.tasks import send_email_task

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/bulk", tags=["Bulk Operations"])


class BulkUploadResponse(BaseModel):
    status: str
    total_rows: int
    users_created: int
    users_updated: int
    errors: int
    event_engine_triggered: bool
    emails_queued: int
    details: List[dict]


class CSVMapping:
    """Maps CSV column names to User model fields."""
    FIELD_MAP = {
        "name": ["name", "full_name", "fullname", "employee_name"],
        "email": ["email", "email_address", "e-mail", "mail"],
        "review_completed": ["review_completed", "review done", "review status"],
        "course_completed": ["course_completed", "course done", "training_completed"],
        "offer_status": ["offer_status", "offer status", "offer"],
        "review_date": ["review_date", "review date", "scheduled_review"],
        "onboarding_completed": ["onboarding_completed", "onboarding done", "onboarded"],
        "timezone": ["timezone", "time_zone", "tz"],
        "time_slot": ["time_slot", "time slot", "slot", "preferred_time"],
    }

    @classmethod
    def get_field_from_header(cls, header: str) -> Optional[str]:
        """Map CSV header to User model field."""
        header_lower = header.lower().strip()
        return next(
            (field for field, aliases in cls.FIELD_MAP.items()
             if header_lower in {a.lower() for a in aliases}),
            None
        )


def parse_boolean(value: str) -> bool:
    """Parse string value to boolean."""
    if not value:
        return False
    return value.lower() in {"true", "yes", "1", "completed", "done"}


def parse_date(value: str) -> Optional[datetime]:
    """Parse date string to datetime."""
    if not value:
        return None
    formats = ["%Y-%m-%d", "%d-%m-%Y", "%m/%d/%Y", "%d/%m/%Y", "%Y/%m/%d"]
    for fmt in formats:
        try:
            return datetime.strptime(value.strip(), fmt)
        except ValueError:
            continue
    return None


@router.post("/upload", response_model=BulkUploadResponse)
async def bulk_upload_csv(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    trigger_event_engine: bool = True,
    db: Session = Depends(get_db),
):
    """
    Upload CSV file with user data and optionally trigger Event Engine.

    Expected CSV columns (case-insensitive):
    - name, email (required)
    - review_completed, course_completed, offer_status, review_date (optional)
    - onboarding_completed, timezone, time_slot (optional)

    Example CSV:
    Name,Email,Review Completed,Course Completed,Offer Status,Review Date,Onboarding Completed
    Arjun Kumar,arjun@gmail.com,true,false,pending,2026-04-18,true
    Sneha Iyer,sneha@gmail.com,false,true,confirmed,2026-04-17,true
    """
    if not file.filename.endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must be a CSV"
        )

    try:
        content = await file.read()
        csv_file = io.StringIO(content.decode("utf-8"))
        reader = csv.DictReader(csv_file)

        if not reader.fieldnames:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="CSV file is empty or has no headers"
            )

        # Map CSV headers to User fields
        header_map = {}
        for header in reader.fieldnames:
            field = CSVMapping.get_field_from_header(header)
            if field:
                header_map[header] = field

        if "name" not in header_map.values() or "email" not in header_map.values():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="CSV must contain 'name' and 'email' columns"
            )

        results = {
            "total_rows": 0,
            "users_created": 0,
            "users_updated": 0,
            "errors": 0,
            "details": [],
        }

        created_users = []

        for row in reader:
            results["total_rows"] += 1
            row_num = results["total_rows"]

            try:
                # Extract values from row
                name = row.get(
                    next(k for k, v in header_map.items() if v == "name"), ""
                ).strip()
                email = row.get(
                    next(k for k, v in header_map.items() if v == "email"), ""
                ).strip().lower()

                if not name or not email:
                    results["errors"] += 1
                    results["details"].append({
                        "row": row_num,
                        "status": "error",
                        "message": "Missing name or email",
                    })
                    continue

                # Check if user exists
                existing_user = db.query(User).filter(User.email == email).first()

                # Extract optional fields
                user_data = {
                    "name": name,
                    "email": email,
                    "review_completed": False,
                    "course_completed": False,
                    "offer_status": "",
                    "review_date": None,
                    "onboarding_completed": False,
                    "timezone": "UTC",
                    "time_slot": None,
                }

                for header, field in header_map.items():
                    value = row.get(header, "").strip()
                    if not value:
                        continue

                    if field in ["review_completed", "course_completed", "onboarding_completed"]:
                        user_data[field] = parse_boolean(value)
                    elif field == "review_date":
                        user_data[field] = parse_date(value)
                    else:
                        user_data[field] = value

                if existing_user:
                    # Update existing user
                    for key, value in user_data.items():
                        setattr(existing_user, key, value)
                    results["users_updated"] += 1
                    results["details"].append({
                        "row": row_num,
                        "status": "updated",
                        "user_id": existing_user.id,
                        "email": email,
                    })
                    created_users.append(existing_user)
                else:
                    # Create new user
                    new_user = User(**user_data)
                    db.add(new_user)
                    db.flush()
                    results["users_created"] += 1
                    results["details"].append({
                        "row": row_num,
                        "status": "created",
                        "user_id": new_user.id,
                        "email": email,
                    })
                    created_users.append(new_user)

            except Exception as e:
                logger.error(f"Error processing row {row_num}: {str(e)}")
                results["errors"] += 1
                results["details"].append({
                    "row": row_num,
                    "status": "error",
                    "message": str(e),
                })

        db.commit()

        # Trigger Event Engine if requested
        emails_queued = 0
        if trigger_event_engine and created_users:
            logger.info("Triggering Event Engine after bulk upload")
            engine = EventEngine(db)
            event_result = engine.process_events()
            emails_queued = event_result.get("emails_queued", 0)

        return BulkUploadResponse(
            status="success",
            total_rows=results["total_rows"],
            users_created=results["users_created"],
            users_updated=results["users_updated"],
            errors=results["errors"],
            event_engine_triggered=trigger_event_engine,
            emails_queued=emails_queued,
            details=results["details"],
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Bulk upload failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process CSV: {str(e)}"
        )


@router.post("/hold-mail", response_model=dict)
def send_hold_mail_bulk(
    user_ids: List[int],
    notification_type: str,
    reason: str,
    db: Session = Depends(get_db),
):
    """
    Send hold mail to multiple users (bulk operation).

    Args:
        user_ids: List of user IDs to send hold mail to
        notification_type: Type of notification (e.g., "Project X", "Onboarding")
        reason: Reason for the hold
    """
    if not user_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="user_ids cannot be empty"
        )

    # Find hold template
    template = db.query(Template).filter(Template.type == "hold").first()
    if not template:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Hold mail template not found. Please create it first."
        )

    queued = 0
    failed = 0

    for user_id in user_ids:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            failed += 1
            continue

        # Create email with custom data for hold mail
        email = Email(
            user_id=user_id,
            template_id=template.id,
            email_type="hold",
            status=EmailStatus.PENDING,
        )
        db.add(email)
        db.commit()
        db.refresh(email)

        # Queue the email
        send_email_task.delay(email.id)
        queued += 1

    return {
        "status": "success",
        "template_id": template.id,
        "users_targeted": len(user_ids),
        "emails_queued": queued,
        "failed": failed,
        "notification_type": notification_type,
    }
