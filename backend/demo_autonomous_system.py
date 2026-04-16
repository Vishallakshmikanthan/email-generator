"""
Complete Demo Script for Autonomous Email Automation System

This script demonstrates the full autonomous pipeline:
1. Creates all 8 email templates
2. Seeds demo users from CSV data
3. Triggers Event Engine automatically
4. Shows expected email triggers
5. Verifies email creation and status tracking

Usage:
    cd backend
    python demo_autonomous_system.py

Prerequisites:
    - Redis running
    - Database migrated
    - Celery worker running (optional for actual sending)
"""
import csv
import io
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, engine
from app.core.database import Base
from app.models.user import User
from app.models.template import Template
from app.models.email import Email, EmailStatus
from app.services.event_engine import EventEngine

# Complete demo dataset with all required fields
DEMO_CSV_DATA = """Name,Email,Review Completed,Course Completed,Offer Status,Review Date,Onboarding Completed,Timezone,Time Slot
Arjun Kumar,arjun@gmail.com,true,false,pending,2026-04-18,true,Asia/Kolkata,10:00 AM
Sneha Iyer,sneha@gmail.com,false,true,confirmed,2026-04-17,true,Asia/Kolkata,2:00 PM
Rahul Das,rahul@gmail.com,false,false,pending,2026-04-17,false,Asia/Kolkata,11:00 AM
Priya Sharma,priya@gmail.com,true,true,confirmed,2026-04-19,true,America/New_York,9:00 AM
Vikram Patel,vikram@gmail.com,false,false,on_hold,2026-04-20,true,Europe/London,3:00 PM
"""

# All 8 email types with templates
EMAIL_TEMPLATES = [
    {
        "type": "feedback_request",
        "subject": "We value your feedback - {{name}}",
        "body": """Dear {{name}},

Thank you for completing your review on {{review_date}}.

Your feedback is valuable to us. Please take a moment to share your experience.

Best regards,
HR Team"""
    },
    {
        "type": "certificate",
        "subject": "Congratulations on your achievement - {{name}}",
        "body": """Dear {{name}},

Congratulations on successfully completing your course!

This certificate recognizes your dedication and accomplishment.

Completion Date: {{date}}

Best regards,
Training Team"""
    },
    {
        "type": "offer_letter",
        "subject": "Job Offer for {{name}}",
        "body": """Dear {{name}},

We are pleased to offer you a position at our company.

Please review the attached offer letter and confirm your acceptance.

Start Date: {{date}}

Best regards,
Hiring Team"""
    },
    {
        "type": "reminder",
        "subject": "Reminder: Your review is scheduled - {{name}}",
        "body": """Dear {{name}},

This is a friendly reminder that your review is scheduled for {{review_date}}.

Time Slot: {{time_slot}}

Please be prepared and on time.

Best regards,
Scheduling Team"""
    },
    {
        "type": "first_review",
        "subject": "Welcome! Your First Review is Scheduled - {{name}}",
        "body": """Dear {{name}},

Welcome to the team! Your onboarding has been completed successfully.

Your first review is scheduled for: {{review_date}}
Time Slot: {{time_slot}}

Please come prepared to discuss your onboarding experience.

Best regards,
HR Team"""
    },
    {
        "type": "weekly_schedule",
        "subject": "Your Weekly Schedule - {{name}}",
        "body": """Dear {{name}},

Here is your schedule for the week of {{date}}:

Time Slot: {{time_slot}}

Please review and confirm your availability.

Best regards,
Scheduling Team"""
    },
    {
        "type": "task",
        "subject": "New Task Assignment - {{name}}",
        "body": """Dear {{name}},

You have been assigned a new task.

Please review all requirements carefully and ensure timely completion.

Assigned Date: {{date}}

Best regards,
Project Manager"""
    },
    {
        "type": "hold",
        "subject": "Important Update: Process on Hold - {{name}}",
        "body": """Dear {{name}},

We are writing to inform you that your process is currently on hold.

Reason: {{feedback}}

We will notify you once there are updates.

Best regards,
Operations Team"""
    },
]


def create_templates(db: Session) -> None:
    """Create all 8 email templates."""
    print("\n" + "=" * 70)
    print("CREATING EMAIL TEMPLATES (8 Types)")
    print("=" * 70)

    for template_data in EMAIL_TEMPLATES:
        existing = db.query(Template).filter(Template.type == template_data["type"]).first()
        if not existing:
            template = Template(**template_data)
            db.add(template)
            print(f"  ✓ Created: {template_data['type']}")
        else:
            print(f"  ✓ Exists:  {template_data['type']}")
    db.commit()


def parse_csv_data(csv_content: str) -> list[dict]:
    """Parse CSV content into list of user data dicts."""
    csv_file = io.StringIO(csv_content)
    reader = csv.DictReader(csv_file)
    return list(reader)


def create_demo_users(db: Session) -> list[User]:
    """Create demo users from CSV data."""
    print("\n" + "=" * 70)
    print("SEEDING DEMO USERS")
    print("=" * 70)

    rows = parse_csv_data(DEMO_CSV_DATA)
    created_users = []

    for row in rows:
        email = row["Email"].strip().lower()

        # Check if user exists
        existing = db.query(User).filter(User.email == email).first()
        if existing:
            print(f"  ✗ Exists:  {row['Name']} ({email})")
            continue

        # Parse review_date
        review_date = None
        if row.get("Review Date"):
            try:
                review_date = datetime.strptime(row["Review Date"].strip(), "%Y-%m-%d")
            except ValueError:
                pass

        # Create user with all fields
        user = User(
            name=row["Name"].strip(),
            email=email,
            review_completed=row.get("Review Completed", "").lower() == "true",
            course_completed=row.get("Course Completed", "").lower() == "true",
            offer_status=row.get("Offer Status", "").strip().lower(),
            review_date=review_date,
            onboarding_completed=row.get("Onboarding Completed", "").lower() == "true",
            timezone=row.get("Timezone", "UTC").strip(),
            time_slot=row.get("Time Slot", "").strip() or None,
            # All sent flags default to False
        )
        db.add(user)
        db.flush()
        created_users.append(user)
        print(f"  ✓ Created: {user.name} (ID: {user.id})")

    db.commit()
    return created_users


def analyze_triggers(users: list[User]) -> dict:
    """Analyze expected email triggers for each user."""
    print("\n" + "=" * 70)
    print("EXPECTED EMAIL TRIGGERS (Event Rules Analysis)")
    print("=" * 70)

    # Simulated "today" for testing (April 16, 2026)
    today = datetime(2026, 4, 16)
    tomorrow = today + timedelta(days=1)

    expected_counts = {
        "review_feedback": 0,
        "certificate": 0,
        "offer_letter": 0,
        "review_reminder": 0,
        "first_review": 0,
        "total": 0,
    }

    for user in users:
        print(f"\n{user.name} ({user.email}):")
        triggers = []

        # Rule 1: Review completed → Feedback email
        if user.review_completed and not user.feedback_sent:
            triggers.append("  → review_feedback (review_completed=true)")
            expected_counts["review_feedback"] += 1
            expected_counts["total"] += 1

        # Rule 2: Course completed → Certificate email
        if user.course_completed and not user.certificate_sent:
            triggers.append("  → certificate (course_completed=true)")
            expected_counts["certificate"] += 1
            expected_counts["total"] += 1

        # Rule 3: Offer confirmed → Offer letter email
        if user.offer_status == "confirmed" and not user.offer_sent:
            triggers.append("  → offer_letter (offer_status=confirmed)")
            expected_counts["offer_letter"] += 1
            expected_counts["total"] += 1

        # Rule 4: Review reminder (1 day before)
        if user.review_date:
            if (user.review_date.year == tomorrow.year and
                user.review_date.month == tomorrow.month and
                user.review_date.day == tomorrow.day and
                not user.reminder_sent):
                triggers.append(f"  → review_reminder (review_date is tomorrow)")
                expected_counts["review_reminder"] += 1
                expected_counts["total"] += 1

        # Rule 5: Onboarding completed → First review email
        if user.onboarding_completed and not user.first_review_sent:
            triggers.append("  → first_review (onboarding_completed=true)")
            expected_counts["first_review"] += 1
            expected_counts["total"] += 1

        if triggers:
            for t in triggers:
                print(t)
        else:
            print("  (no emails triggered)")

    return expected_counts


def run_event_engine(db: Session) -> dict:
    """Run Event Engine and return results."""
    print("\n" + "=" * 70)
    print("RUNNING EVENT ENGINE (Autonomous Trigger)")
    print("=" * 70)

    engine = EventEngine(db)
    result = engine.process_events()

    print(f"\nEvent Engine Results:")
    print(f"  Status: {result['status']}")
    print(f"  Users Processed: {result['users_processed']}")
    print(f"  Emails Queued: {result['emails_queued']}")
    print(f"  Skipped: {result['skipped']}")
    print(f"  Errors: {result['errors']}")
    print(f"  Timestamp: {result['timestamp']}")

    return result


def verify_results(db: Session, expected: dict) -> None:
    """Verify created emails and updated user flags."""
    print("\n" + "=" * 70)
    print("VERIFICATION RESULTS")
    print("=" * 70)

    # Check all emails created by Event Engine
    event_types = [
        "review_feedback", "certificate", "offer_letter",
        "review_reminder", "first_review"
    ]

    emails = db.query(Email).filter(Email.email_type.in_(event_types)).all()

    print(f"\nEmails Created by Event Engine:")
    print(f"  Total: {len(emails)}")

    by_type = {}
    for email in emails:
        by_type.setdefault(email.email_type, []).append(email)

    for etype in event_types:
        count = len(by_type.get(etype, []))
        expected_count = expected.get(etype, 0)
        status = "✓" if count == expected_count else "✗"
        print(f"  {status} {etype}: {count} (expected: {expected_count})")

    # Show email details
    print(f"\nEmail Details:")
    for email in emails:
        user = db.query(User).filter(User.id == email.user_id).first()
        print(f"  - {email.email_type} → {user.name if user else 'Unknown'} "
              f"(status: {email.status.value}, id: {email.id})")

    # Check updated user flags
    print(f"\nUser Sent Flags (Duplication Prevention):")
    users = db.query(User).filter(User.email.in_([
        "arjun@gmail.com", "sneha@gmail.com", "rahul@gmail.com",
        "priya@gmail.com", "vikram@gmail.com"
    ])).all()

    for user in users:
        flags = {
            "feedback": user.feedback_sent,
            "certificate": user.certificate_sent,
            "offer": user.offer_sent,
            "reminder": user.reminder_sent,
            "first_review": user.first_review_sent,
        }
        active_flags = [k for k, v in flags.items() if v]
        print(f"  {user.name}: {', '.join(active_flags) if active_flags else '(none)'}")


def show_autonomous_pipeline() -> None:
    """Display the full autonomous pipeline."""
    print("\n" + "=" * 70)
    print("AUTONOMOUS PIPELINE FLOW")
    print("=" * 70)
    print("""
┌──────────────────────────────────────────────────────────────────────┐
│  DATA SOURCES                                                        │
│  • Database Changes (Event Engine monitors every 5 min)             │
│  • CSV Bulk Upload (/bulk/upload endpoint)                           │
│  • Direct User Updates (triggers Event Engine)                       │
└──────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌──────────────────────────────────────────────────────────────────────┐
│  EVENT ENGINE (process_events)                                       │
│  • Monitors: review_completed, course_completed, offer_status       │
│  • Monitors: review_date, onboarding_completed                       │
│  • Evaluates 5 trigger rules                                         │
│  • Prevents duplicates via database flags                            │
└──────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌──────────────────────────────────────────────────────────────────────┐
│  TEMPLATE RENDERING                                                │
│  • Loads template by type                                            │
│  • Replaces placeholders: {{name}}, {{date}}, {{review_date}}         │
│  • Replaces: {{time_slot}}, {{feedback}}                             │
└──────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌──────────────────────────────────────────────────────────────────────┐
│  AI REVIEW SYSTEM (ReviewService)                                    │
│  • Checks clarity and professionalism                                │
│  • Checks completeness and structure                               │
│  • Blocks low-quality emails                                         │
└──────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌──────────────────────────────────────────────────────────────────────┐
│  PDF GENERATION (if required)                                        │
│  • Offer Letter → {FullName}_Offer_Letter.pdf                      │
│  • Certificate → {FullName}_Certificate.pdf                          │
│  • Task Sheet → {FullName}_Task.pdf                                  │
└──────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌──────────────────────────────────────────────────────────────────────┐
│  CELERY QUEUE                                                        │
│  • Email queued with retry logic                                     │
│  • Exponential backoff: 1min, 2min, 4min                             │
│  • Max 3 retry attempts                                              │
└──────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌──────────────────────────────────────────────────────────────────────┐
│  EMAIL SEND (SendGrid)                                               │
│  • Sends with attachment if generated                                │
│  • Demo mode available for testing                                   │
└──────────────────────────────────────────────────────────────────────┘
                                  │
                                  ▼
┌──────────────────────────────────────────────────────────────────────┐
│  LOGGING & TRACKING                                                  │
│  • status: pending → sent/failed                                   │
│  • sent_time, attachment_path stored                                 │
│  • retry_count tracked                                               │
│  • Logs with error details                                           │
└──────────────────────────────────────────────────────────────────────┘
""")


def show_email_types() -> None:
    """Display all 8 email types."""
    print("\n" + "=" * 70)
    print("ALL 8 EMAIL TYPES SUPPORTED")
    print("=" * 70)
    print("""
1. REVIEW FEEDBACK MAIL
   Trigger: review_completed = true
   Template: feedback_request
   PDF: No

2. CERTIFICATE MAIL
   Trigger: course_completed = true
   Template: certificate
   PDF: Yes ({FullName}_Certificate.pdf)

3. OFFER LETTER MAIL
   Trigger: offer_status = "confirmed"
   Template: offer_letter
   PDF: Yes ({FullName}_Offer_Letter.pdf)

4. REVIEW REMINDER MAIL
   Trigger: review_date = tomorrow
   Template: reminder
   PDF: No

5. FIRST REVIEW MAIL
   Trigger: onboarding_completed = true
   Template: first_review
   PDF: No

6. WEEKLY SCHEDULE MAIL
   Trigger: Celery Beat (weekly cron)
   Template: weekly_schedule
   PDF: No

7. TASK ALLOCATION MAIL
   Trigger: Manual or scheduled
   Template: task
   PDF: Yes ({FullName}_Task.pdf)

8. HOLD MAIL (Bulk Supported)
   Trigger: Manual bulk operation
   Template: hold
   PDF: No
""")


def main():
    print("=" * 70)
    print("AUTONOMOUS EMAIL AUTOMATION SYSTEM - COMPLETE DEMO")
    print("=" * 70)
    print("\nThis demo showcases a fully autonomous email system that:")
    print("  • Monitors database changes automatically")
    print("  • Triggers emails based on 5 event rules")
    print("  • Prevents duplicate sends via database flags")
    print("  • Supports all 8 email types with PDF generation")
    print("  • Includes AI review before sending")
    print("  • Uses Celery + Redis for queue and scheduling")

    db = SessionLocal()
    try:
        # Step 1: Create templates
        create_templates(db)

        # Step 2: Create demo users
        created_users = create_demo_users(db)

        if not created_users:
            print("\n⚠ No new users created. Fetching existing users for analysis...")
            created_users = db.query(User).filter(User.email.in_([
                "arjun@gmail.com", "sneha@gmail.com", "rahul@gmail.com",
                "priya@gmail.com", "vikram@gmail.com"
            ])).all()

        # Step 3: Analyze expected triggers
        expected = analyze_triggers(created_users)

        # Step 4: Run Event Engine
        result = run_event_engine(db)

        # Step 5: Verify results
        verify_results(db, expected)

        # Step 6: Show pipeline
        show_autonomous_pipeline()

        # Step 7: Show email types
        show_email_types()

        # Summary
        print("\n" + "=" * 70)
        print("DEMO SUMMARY")
        print("=" * 70)
        print(f"""
✓ Templates Created: 8 email types
✓ Demo Users: {len(created_users)}
✓ Expected Emails: {expected['total']}
✓ Actually Queued: {result['emails_queued']}
✓ Status: {'SUCCESS' if result['emails_queued'] == expected['total'] else 'CHECK ERRORS'}

Next Steps:
1. Start Celery Worker: celery -A app.workers.celery_app worker --loglevel=info
2. Start Celery Beat: celery -A app.workers.celery_app beat --loglevel=info
3. Check email logs in worker output
4. Verify email statuses via API: GET /emails/

For CSV Upload:
  POST /bulk/upload with CSV file
  Automatically triggers Event Engine
""")

    except Exception as e:
        print(f"\n✗ Error: {str(e)}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


if __name__ == "__main__":
    main()
