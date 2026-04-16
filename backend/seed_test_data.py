"""
Seed script to populate test data for Event Engine validation.

Usage:
    cd backend
    python seed_test_data.py

This script:
1. Creates the sample users from your test data
2. Creates required templates (if missing)
3. Runs Event Engine to verify email triggers
"""
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, engine
from app.core.database import Base
from app.models.user import User
from app.models.template import Template
from app.services.event_engine import EventEngine

# Sample test data
TEST_USERS = [
    {
        "name": "Arjun Kumar",
        "email": "arjun@gmail.com",
        "review_completed": True,
        "course_completed": False,
        "offer_status": "pending",
        "review_date": "2026-04-18",  # Review in 2 days (assuming today is 2026-04-16)
    },
    {
        "name": "Sneha Iyer",
        "email": "sneha@gmail.com",
        "review_completed": False,
        "course_completed": True,
        "offer_status": "confirmed",
        "review_date": "2026-04-17",  # Review tomorrow
    },
    {
        "name": "Rahul Das",
        "email": "rahul@gmail.com",
        "review_completed": False,
        "course_completed": False,
        "offer_status": "pending",
        "review_date": "2026-04-17",  # Review tomorrow
    },
]

REQUIRED_TEMPLATES = [
    {
        "type": "feedback_request",
        "subject": "We value your feedback",
        "body": "Hi {{name}},<br><br>Thank you for completing your review. Please share your feedback.",
    },
    {
        "type": "certificate",
        "subject": "Your Course Completion Certificate",
        "body": "Congratulations {{name}}!<br><br>You have successfully completed the course.",
    },
    {
        "type": "offer_letter",
        "subject": "Job Offer from Our Company",
        "body": "Dear {{name}},<br><br>We are pleased to offer you the position.",
    },
    {
        "type": "reminder",
        "subject": "Reminder: Upcoming Review",
        "body": "Hi {{name}},<br><br>This is a reminder that your review is scheduled for {{review_date}}.",
    },
]


def create_templates(db: Session) -> None:
    """Create required templates if they don't exist."""
    for template_data in REQUIRED_TEMPLATES:
        existing = db.query(Template).filter(Template.type == template_data["type"]).first()
        if not existing:
            template = Template(**template_data)
            db.add(template)
            print(f"✓ Created template: {template_data['type']}")
        else:
            print(f"✓ Template exists: {template_data['type']}")
    db.commit()


def create_test_users(db: Session) -> list[User]:
    """Create test users from sample data."""
    created_users = []

    for user_data in TEST_USERS:
        # Check if user exists
        existing = db.query(User).filter(User.email == user_data["email"]).first()
        if existing:
            print(f"✗ User already exists: {user_data['email']}")
            continue

        # Parse review_date
        review_date = None
        if user_data["review_date"]:
            review_date = datetime.strptime(user_data["review_date"], "%Y-%m-%d")

        # Create user
        user = User(
            name=user_data["name"],
            email=user_data["email"],
            review_completed=user_data["review_completed"],
            course_completed=user_data["course_completed"],
            offer_status=user_data["offer_status"],
            review_date=review_date,
            # All sent flags default to False
        )
        db.add(user)
        db.flush()  # Get ID
        created_users.append(user)
        print(f"✓ Created user: {user.name} (ID: {user.id})")

    db.commit()
    return created_users


def analyze_expected_triggers(users: list[User]) -> None:
    """Analyze and display expected email triggers for each user."""
    print("\n" + "=" * 60)
    print("EXPECTED EMAIL TRIGGERS")
    print("=" * 60)

    today = datetime(2026, 4, 16)  # Simulated "today" for testing

    for user in users:
        print(f"\n{user.name} ({user.email}):")
        triggers = []

        # Rule 1: Review completed
        if user.review_completed and not user.feedback_sent:
            triggers.append("  → review_feedback (review_completed=true)")

        # Rule 2: Course completed
        if user.course_completed and not user.certificate_sent:
            triggers.append("  → certificate (course_completed=true)")

        # Rule 3: Offer confirmed
        if user.offer_status.lower() == "confirmed" and not user.offer_sent:
            triggers.append("  → offer_letter (offer_status=confirmed)")

        # Rule 4: Review reminder (1 day before)
        if user.review_date:
            tomorrow = today + timedelta(days=1)
            if (user.review_date.year == tomorrow.year and
                user.review_date.month == tomorrow.month and
                user.review_date.day == tomorrow.day and
                not user.reminder_sent):
                triggers.append(f"  → review_reminder (review_date is {user.review_date.strftime('%Y-%m-%d')})")

        if triggers:
            for t in triggers:
                print(t)
        else:
            print("  (no emails triggered)")


def run_event_engine(db: Session) -> None:
    """Run Event Engine and show results."""
    print("\n" + "=" * 60)
    print("RUNNING EVENT ENGINE")
    print("=" * 60)

    engine = EventEngine(db)
    result = engine.process_events()

    print(f"\nStatus: {result['status']}")
    print(f"Users processed: {result['users_processed']}")
    print(f"Emails queued: {result['emails_queued']}")
    print(f"Skipped: {result['skipped']}")
    print(f"Errors: {result['errors']}")
    print(f"Timestamp: {result['timestamp']}")


def verify_results(db: Session) -> None:
    """Verify created emails and updated user flags."""
    from app.models.email import Email

    print("\n" + "=" * 60)
    print("VERIFICATION")
    print("=" * 60)

    # Check created emails
    emails = db.query(Email).filter(Email.email_type.in_([
        "review_feedback", "certificate", "offer_letter", "review_reminder"
    ])).all()

    print(f"\nEmails created by Event Engine: {len(emails)}")
    for email in emails:
        user = db.query(User).filter(User.id == email.user_id).first()
        print(f"  - {email.email_type} for {user.name if user else 'Unknown'} (status: {email.status.value})")

    # Check updated user flags
    print("\nUser sent flags after processing:")
    users = db.query(User).filter(User.email.in_([u["email"] for u in TEST_USERS])).all()
    for user in users:
        print(f"  {user.name}:")
        print(f"    feedback_sent={user.feedback_sent}, certificate_sent={user.certificate_sent}, offer_sent={user.offer_sent}, reminder_sent={user.reminder_sent}")


def main():
    print("=" * 60)
    print("EVENT ENGINE TEST DATA SEEDER")
    print("=" * 60)

    db = SessionLocal()
    try:
        # Step 1: Create required templates
        print("\n[Step 1] Creating templates...")
        create_templates(db)

        # Step 2: Create test users
        print("\n[Step 2] Creating test users...")
        created_users = create_test_users(db)

        if not created_users:
            print("\nNo new users created. Exiting.")
            return

        # Step 3: Analyze expected triggers
        analyze_expected_triggers(created_users)

        # Step 4: Run Event Engine
        run_event_engine(db)

        # Step 5: Verify results
        verify_results(db)

        print("\n" + "=" * 60)
        print("SEED COMPLETE")
        print("=" * 60)
        print("\nCheck Celery worker logs for actual email sending.")

    except Exception as e:
        print(f"\nError: {str(e)}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()


if __name__ == "__main__":
    main()
