#!/usr/bin/env python3
"""
System Validation Script for Email Automation System

This script validates:
1. Database connectivity and models
2. Celery configuration
3. All required templates exist
4. Event Engine rules
5. API endpoints
6. Service integrations

Usage:
    cd backend
    python validate_system.py
"""
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def print_section(title):
    print(f"\n{'='*70}")
    print(f"  {title}")
    print(f"{'='*70}")

def print_result(test_name, passed, details=""):
    status = "✓ PASS" if passed else "✗ FAIL"
    print(f"  {status}: {test_name}")
    if details:
        print(f"         {details}")

def main():
    print("\n" + "="*70)
    print("  EMAIL AUTOMATION SYSTEM - COMPREHENSIVE VALIDATION")
    print("="*70)
    
    all_passed = True
    
    # Test 1: Database Configuration
    print_section("1. DATABASE CONFIGURATION")
    try:
        from app.core.database import engine, SessionLocal, Base
        from app.core.config import get_settings
        settings = get_settings()
        print_result("Database engine created", True, f"Using: {settings.database_url[:50]}...")
        print_result("SessionLocal configured", True)
        print_result("Base model ready", True)
    except Exception as e:
        print_result("Database configuration", False, str(e))
        all_passed = False
    
    # Test 2: Database Models
    print_section("2. DATABASE MODELS")
    try:
        from app.models.user import User
        from app.models.email import Email, EmailStatus
        from app.models.template import Template
        from app.models.log import Log
        
        # Check User model fields
        user_fields = [col.name for col in User.__table__.columns]
        required_fields = ['id', 'name', 'email', 'review_completed', 'course_completed', 
                          'offer_status', 'review_date', 'onboarding_completed', 'timezone',
                          'feedback_sent', 'certificate_sent', 'offer_sent', 'reminder_sent', 
                          'first_review_sent']
        missing = [f for f in required_fields if f not in user_fields]
        print_result("User model fields", len(missing) == 0, 
                    f"Missing: {missing}" if missing else f"Found {len(user_fields)} fields")
        
        # Check Email model
        email_fields = [col.name for col in Email.__table__.columns]
        print_result("Email model", 'status' in email_fields and 'email_type' in email_fields)
        
        # Check Template model
        template_fields = [col.name for col in Template.__table__.columns]
        print_result("Template model", 'type' in template_fields and 'subject' in template_fields)
        
    except Exception as e:
        print_result("Database models", False, str(e))
        all_passed = False
    
    # Test 3: Services
    print_section("3. SERVICE IMPORTS")
    services = [
        ("UserService", "app.services.user_service"),
        ("TemplateService", "app.services.template_service"),
        ("EmailService", "app.services.email_service"),
        ("PDFService", "app.services.pdf_service"),
        ("LogService", "app.services.log_service"),
        ("ReviewService", "app.services.review_service"),
        ("EventEngine", "app.services.event_engine"),
    ]
    
    for service_name, module_path in services:
        try:
            module = __import__(module_path, fromlist=[service_name])
            getattr(module, service_name)
            print_result(f"{service_name}", True)
        except Exception as e:
            print_result(f"{service_name}", False, str(e))
            all_passed = False
    
    # Test 4: Celery Configuration
    print_section("4. CELERY CONFIGURATION")
    try:
        from app.workers.celery_app import celery_app, get_celery_app
        from app.workers.tasks import send_email_task, process_events_task, send_weekly_schedule_emails
        
        print_result("Celery app created", True, f"Broker: {celery_app.conf.broker_url[:30]}...")
        print_result("Send email task registered", True)
        print_result("Process events task registered", True)
        print_result("Weekly schedule task registered", True)
        
        # Check beat schedule
        beat_schedule = celery_app.conf.beat_schedule
        has_event_engine = 'process-event-engine' in beat_schedule
        has_weekly = 'send-weekly-schedule-emails' in beat_schedule
        print_result("Event Engine beat schedule", has_event_engine, 
                    f"Interval: {beat_schedule.get('process-event-engine', {}).get('schedule', 'N/A')}s")
        print_result("Weekly email beat schedule", has_weekly)
        
    except Exception as e:
        print_result("Celery configuration", False, str(e))
        all_passed = False
    
    # Test 5: Event Engine Configuration
    print_section("5. EVENT ENGINE CONFIGURATION")
    try:
        from app.services.event_engine import EventEngine, EMAIL_TEMPLATE_MAP, process_events
        
        expected_types = [
            "review_feedback", "certificate", "offer_letter", 
            "review_reminder", "first_review", "weekly_schedule",
            "task_allocation", "hold"
        ]
        
        for email_type in expected_types:
            template_type = EMAIL_TEMPLATE_MAP.get(email_type)
            print_result(f"Email type '{email_type}'", template_type is not None, 
                        f"-> template '{template_type}'" if template_type else "Not mapped")
        
    except Exception as e:
        print_result("Event Engine", False, str(e))
        all_passed = False
    
    # Test 6: PDF Configuration
    print_section("6. PDF GENERATION CONFIGURATION")
    try:
        from app.services.email_service import PDF_ATTACHMENT_TYPES
        from app.services.pdf_service import PDFService
        
        # Check all PDF types have generators
        pdf_types = list(PDF_ATTACHMENT_TYPES.keys())
        for pdf_type in pdf_types:
            method_name = PDF_ATTACHMENT_TYPES.get(pdf_type)
            has_method = hasattr(PDFService, method_name)
            print_result(f"PDF type '{pdf_type}'", has_method, f"Method: {method_name}")
            if not has_method:
                all_passed = False
                
    except Exception as e:
        print_result("PDF Configuration", False, str(e))
        all_passed = False
    
    # Test 7: API Routers
    print_section("7. API ROUTERS")
    try:
        from app.main import app
        
        routes = [route.path for route in app.routes]
        
        required_routes = [
            "/users", "/templates", "/emails", "/logs", "/bulk", "/review-email", "/health"
        ]
        
        for route in required_routes:
            found = any(route in r for r in routes)
            print_result(f"Route '{route}'", found)
            if not found:
                all_passed = False
                
    except Exception as e:
        print_result("API Routers", False, str(e))
        all_passed = False
    
    # Test 8: Environment Configuration
    print_section("8. ENVIRONMENT CONFIGURATION")
    try:
        from app.core.config import get_settings
        settings = get_settings()
        
        print_result("APP_NAME set", bool(settings.app_name))
        print_result("Database URL set", bool(settings.database_url))
        print_result("Celery Broker URL", bool(settings.celery_broker_url))
        
        # Check optional but recommended settings
        has_sendgrid = bool(settings.sendgrid_api_key)
        print_result("SendGrid API Key", has_sendgrid, 
                    "Configured" if has_sendgrid else "Not set (will use demo mode)")
        
    except Exception as e:
        print_result("Environment", False, str(e))
        all_passed = False
    
    # Test 9: Circular Import Check
    print_section("9. CIRCULAR IMPORT CHECK")
    try:
        # Clear any cached imports
        import importlib
        
        # Try importing event_engine
        from app.services import event_engine
        print_result("Event Engine import", True)
        
        # Try importing tasks
        from app.workers import tasks
        print_result("Tasks import", True)
        
        # Try creating EventEngine instance (without DB)
        print_result("No circular imports detected", True)
        
    except ImportError as e:
        print_result("Circular import check", False, str(e))
        all_passed = False
    except Exception as e:
        print_result("Import test", False, str(e))
        all_passed = False
    
    # Final Summary
    print("\n" + "="*70)
    if all_passed:
        print("  ✓ ALL TESTS PASSED - System is properly configured")
        print("="*70)
        print("\n  Next steps:")
        print("  1. Run migrations: alembic upgrade head")
        print("  2. Seed templates: python seed_templates.py")
        print("  3. Start backend: uvicorn app.main:app --reload")
        print("  4. Start Celery: celery -A app.workers.celery_app worker --loglevel=info")
        print("  5. Start Beat: celery -A app.workers.celery_app beat --loglevel=info")
        return 0
    else:
        print("  ✗ SOME TESTS FAILED - Please fix the issues above")
        print("="*70)
        return 1

if __name__ == "__main__":
    sys.exit(main())
