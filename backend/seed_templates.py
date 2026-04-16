"""
Seed script to create default email templates.
Run: cd backend && ..\venv\Scripts\python.exe seed_templates.py
"""
import requests

BASE_URL = "http://localhost:8000"

# Ready-to-use templates
default_templates = [
    # HR Templates (with PDF)
    {
        "type": "offer_letter",
        "subject": "Job Offer - {{position}} Position",
        "body": """Dear {{name}},

We are pleased to offer you a position as {{position}} at our company. After careful consideration of your qualifications and experience, we believe you will be a valuable addition to our team.

Position: {{position}}
Start Date: {{start_date}}

This offer includes:
• Competitive salary package
• Comprehensive health benefits
• Professional development opportunities
• Flexible work arrangements

Please confirm your acceptance by responding to this email.

Sincerely,
The Hiring Team"""
    },
    {
        "type": "certificate",
        "subject": "Certificate of Completion - {{course}}",
        "body": """Dear {{name}},

Congratulations on successfully completing the {{course}} program!

This certificate recognizes your dedication and accomplishment. You have met all requirements and demonstrated proficiency in the subject matter.

Course: {{course}}
Completion Date: {{completion_date}}

Best regards,
Training Team"""
    },
    {
        "type": "appraisal",
        "subject": "Performance Review - {{review_period}}",
        "body": """Dear {{name}},

Your performance review for {{review_period}} has been completed.

Position: {{position}}
Review Period: {{review_period}}

Summary:
• Demonstrates strong technical skills
• Shows initiative in problem-solving
• Collaborates effectively with team members
• Meets deadlines consistently

Goals for next period include continued professional development and mentoring opportunities.

Best regards,
Management Team"""
    },
    {
        "type": "task",
        "subject": "New Task Assignment - {{task}}",
        "body": """Dear {{name}},

You have been assigned a new task.

Task: {{task}}
Deadline: {{deadline}}

Please review all requirements carefully and ensure timely completion. Report any blockers or challenges immediately.

Best regards,
Project Manager"""
    },
    # Finance Templates (with PDF)
    {
        "type": "invoice",
        "subject": "Invoice {{invoice_number}} - Payment Due",
        "body": """Dear {{name}},

Please find attached your invoice for services rendered.

Invoice Number: {{invoice_number}}
Amount Due: {{amount}}

Payment is due within 30 days. For questions, contact our billing department.

Thank you for your business!

Accounts Team"""
    },
    {
        "type": "receipt",
        "subject": "Payment Receipt - {{transaction_id}}",
        "body": """Dear {{name}},

Thank you for your payment!

Transaction ID: {{transaction_id}}
Amount Paid: {{amount}}
Date: {{date}}

This receipt confirms your payment has been received and processed.

We appreciate your business!

Billing Team"""
    },
    # Meeting Templates (with PDF)
    {
        "type": "meeting_notes",
        "subject": "Meeting Notes - {{meeting_title}}",
        "body": """Dear {{name}},

Thank you for attending {{meeting_title}}.

Meeting Date: {{date}}

Key Discussion Points:
• Agenda items discussed
• Action items assigned
• Decisions made
• Follow-up required

Please complete any assigned action items before the next meeting.

Best regards,
Meeting Organizer"""
    },
    # General Communication (no PDF)
    {
        "type": "welcome",
        "subject": "Welcome to {{company_name}}!",
        "body": """Dear {{name}},

Welcome to {{company_name}}! We're excited to have you on board.

Your account has been created successfully. You can log in at:
{{login_url}}

If you have any questions, our support team is here to help.

Best regards,
The {{company_name}} Team"""
    },
    {
        "type": "notification",
        "subject": "Important {{notification_type}}",
        "body": """Dear {{name}},

We wanted to inform you about an important {{notification_type}}.

{{action_required}}

If you have any questions, please don't hesitate to contact us.

Best regards,
Team"""
    },
    {
        "type": "reminder",
        "subject": "Reminder: {{event_name}} at {{event_time}}",
        "body": """Dear {{name}},

This is a friendly reminder about your upcoming {{event_name}}.

Time: {{event_time}}
Date: {{date}}

Please be prepared and on time.

Best regards,
Team"""
    },
    {
        "type": "newsletter",
        "subject": "{{month}} Newsletter",
        "body": """Dear {{name}},

Here's what's happening this {{month}}:

{{highlights}}

Stay tuned for more updates!

Best regards,
Marketing Team"""
    },
    {
        "type": "feedback_request",
        "subject": "We value your feedback on {{service_name}}",
        "body": """Dear {{name}},

We hope you enjoyed using {{service_name}}. Your feedback is valuable to us.

Please take a moment to share your experience:
{{survey_url}}

Thank you for helping us improve!

Best regards,
Customer Success Team"""
    },
    # Weekly Schedule Template
    {
        "type": "weekly_schedule",
        "subject": "Your Weekly Schedule - {{date}}",
        "body": """Dear {{name}},

Here is your schedule for the week of {{date}}:

{{schedule_details}}

Time Slot: {{time_slot}}

Please review and confirm your availability.

Best regards,
Scheduling Team"""
    },
    # First Review Template
    {
        "type": "first_review",
        "subject": "Welcome! Your First Review is Scheduled",
        "body": """Dear {{name}},

Welcome to the team! Your onboarding has been completed successfully.

Your first review is scheduled for: {{review_date}}
Time Slot: {{time_slot}}

Please come prepared to discuss:
• Your onboarding experience
• Initial goals and expectations
• Any questions or feedback

We're excited to have you on board!

Best regards,
HR Team"""
    },
    # Hold Mail Template (Bulk Support)
    {
        "type": "hold",
        "subject": "Important Update: {{notification_type}}",
        "body": """Dear {{name}},

We are writing to inform you that {{notification_type}} is currently on hold.

Reason: {{feedback}}

Next Steps:
• We will notify you once there are updates
• Please check your email regularly
• Contact us if you have any questions

We appreciate your patience and understanding.

Best regards,
Operations Team"""
    },
]


def seed_templates():
    """Create default templates via API."""
    print("Seeding templates...")
    
    created = 0
    failed = 0
    
    for template in default_templates:
        try:
            response = requests.post(
                f"{BASE_URL}/templates/",
                json=template,
                timeout=5
            )
            if response.status_code == 201:
                print(f"  ✓ Created: {template['type']}")
                created += 1
            else:
                print(f"  ✗ Failed: {template['type']} - {response.status_code}")
                failed += 1
        except Exception as e:
            print(f"  ✗ Error: {template['type']} - {str(e)}")
            failed += 1
    
    print(f"\nDone! Created: {created}, Failed: {failed}")
    print(f"View templates at: {BASE_URL}/templates/")


if __name__ == "__main__":
    seed_templates()
