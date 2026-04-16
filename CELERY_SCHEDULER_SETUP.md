# Celery + Redis Scheduler - Implementation Summary

## Overview
Extended the FastAPI backend with Celery and Redis to enable background job scheduling for automated email sending.

---

## New Features

| Feature | Description |
|---------|-------------|
| **Background Tasks** | Emails processed asynchronously via Celery workers |
| **Scheduled Emails** | Delayed sending with `scheduled_time` parameter |
| **Retry Mechanism** | Up to 3 retries with exponential backoff (1min, 2min, 4min) |
| **Periodic Tasks** | Weekly schedule emails (every Sunday via Celery Beat) |
| **Graceful Degradation** | Email sends even if PDF generation fails |

---

## New Files Created

### 1. `app/workers/__init__.py`
Workers module initialization.

### 2. `app/workers/celery_app.py`
Celery application configuration with:
- Redis broker and backend
- JSON serialization
- Task time limits
- Beat schedule for weekly tasks
- Worker settings

### 3. `app/workers/tasks.py`
Background task definitions:
- `send_email_task()` - Main email sending with retries
- `send_weekly_schedule_emails()` - Periodic weekly emails
- `process_scheduled_emails()` - Check and send pending scheduled emails

---

## Modified Files

### 1. `requirements.txt`
Added:
```
celery==5.3.6
redis==5.0.1
```

### 2. `app/core/config.py`
Added Redis/Celery settings:
```python
redis_url: str = "redis://localhost:6379/0"
celery_broker_url: str = ""
celery_result_backend: str = ""
```

### 3. `app/api/emails.py`
**Major change**: API now queues tasks instead of directly sending.

**Old behavior**: `EmailService.create_and_send_email(db, email)` - synchronous
**New behavior**: 
1. Create email record (status=PENDING)
2. Queue Celery task
3. Return immediately with queue status

---

## Environment Variables (.env)

Add these to your `.env` file:

```bash
# Redis Configuration
REDIS_URL=redis://localhost:6379/0

# For Upstash Redis (production)
# REDIS_URL=rediss://default:password@host.upstash.io:6379/0

# Optional: Explicit Celery URLs (defaults to REDIS_URL if not set)
# CELERY_BROKER_URL=redis://localhost:6379/0
# CELERY_RESULT_BACKEND=redis://localhost:6379/0
```

---

## Run Commands

### Development (Local Redis)

**1. Start Redis Server:**
```bash
# macOS (with Homebrew)
brew install redis
brew services start redis

# Linux (Ubuntu/Debian)
sudo apt install redis-server
sudo service redis-server start

# Docker
docker run -d -p 6379:6379 --name redis redis:alpine

# Verify Redis is running
redis-cli ping
# Should return: PONG
```

**2. Start FastAPI Server:**
```bash
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8005
```

**3. Start Celery Worker (in new terminal):**
```bash
cd backend
celery -A app.workers.celery_app worker --loglevel=info -Q celery
```

**4. Start Celery Beat (for periodic tasks, in new terminal):**
```bash
cd backend
celery -A app.workers.celery_app beat --loglevel=info
```

---

### Production (Upstash Redis - Recommended)

**1. Set Environment Variables:**
```bash
export REDIS_URL=rediss://default:YOUR_PASSWORD@YOUR_HOST.upstash.io:6379/0
export DATABASE_URL=postgresql://...
export SENDGRID_API_KEY=SG.xxx
```

**2. Run Celery Worker:**
```bash
celery -A app.workers.celery_app worker --loglevel=info --concurrency=4
```

**3. Run Celery Beat (separate process):**
```bash
celery -A app.workers.celery_app beat --loglevel=info
```

---

### Quick Start Script

Create `start_services.sh`:

```bash
#!/bin/bash

echo "Starting Email Automation Services..."

# Start Redis (if local)
if command -v redis-server &> /dev/null; then
    echo "Starting Redis..."
    redis-server --daemonize yes
fi

# Start FastAPI
echo "Starting FastAPI..."
uvicorn app.main:app --host 0.0.0.0 --port 8005 &

# Start Celery Worker
echo "Starting Celery Worker..."
celery -A app.workers.celery_app worker --loglevel=info &

# Start Celery Beat
echo "Starting Celery Beat..."
celery -A app.workers.celery_app beat --loglevel=info &

echo "All services started!"
echo "FastAPI: http://localhost:8005"
echo "Docs: http://localhost:8005/docs"
```

---

## Example Requests

### 1. Immediate Email (Queued Immediately)

```bash
curl -X POST "http://localhost:8005/emails/" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": 1,
    "template_id": 1
  }'
```

**Response:**
```json
{
  "id": 1,
  "user_id": 1,
  "template_id": 1,
  "status": "pending",
  "scheduled_time": null,
  "sent_time": null,
  "attachment_path": null,
  "message": "Email queued for immediate sending"
}
```

---

### 2. Scheduled Email (Delayed Sending)

```bash
# Schedule for 1 hour from now
curl -X POST "http://localhost:8005/emails/" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": 1,
    "template_id": 2,
    "scheduled_time": "2024-01-20T15:30:00"
  }'
```

**Response:**
```json
{
  "id": 2,
  "user_id": 1,
  "template_id": 2,
  "status": "pending",
  "scheduled_time": "2024-01-20T15:30:00",
  "sent_time": null,
  "attachment_path": null,
  "message": "Email scheduled for 2024-01-20T15:30:00"
}
```

---

### 3. Check Email Status

```bash
curl "http://localhost:8005/emails/1"
```

**Response (Pending):**
```json
{
  "id": 1,
  "user_id": 1,
  "template_id": 1,
  "status": "pending",
  "scheduled_time": null,
  "sent_time": null,
  "attachment_path": null
}
```

**Response (Sent with Attachment):**
```json
{
  "id": 1,
  "user_id": 1,
  "template_id": 1,
  "status": "sent",
  "scheduled_time": null,
  "sent_time": "2024-01-15T10:30:00",
  "attachment_path": "generated_pdfs/John_Doe_Offer_Letter.pdf"
}
```

---

### 4. Create Weekly Schedule Template

```bash
curl -X POST "http://localhost:8005/templates/" \
  -H "Content-Type: application/json" \
  -d '{
    "type": "weekly_schedule",
    "subject": "Your Weekly Schedule",
    "body": "Dear {{name}},<br><br>Here is your schedule for the week of {{date}}..."
  }'
```

---

## Architecture

```
┌─────────────┐     ┌──────────────┐     ┌─────────────┐
│   Client    │────▶│  FastAPI     │────▶│  Database   │
│  (API Call) │     │  (/emails)   │     │  (Email)    │
└─────────────┘     └──────────────┘     └─────────────┘
                            │
                            │ Queue Task
                            ▼
                    ┌──────────────┐
                    │    Redis     │
                    │   (Broker)   │
                    └──────────────┘
                            │
              ┌─────────────┼─────────────┐
              ▼             ▼             ▼
        ┌──────────┐  ┌──────────┐  ┌──────────┐
        │ Celery   │  │ Celery   │  │ Celery   │
        │ Worker 1 │  │ Worker 2 │  │ Beat     │
        └──────────┘  └──────────┘  └──────────┘
              │             │             │
              └─────────────┴─────────────┘
                            │
                            ▼
                    ┌──────────────┐
                    │  SendGrid    │
                    │  + PDF Gen   │
                    └──────────────┘
```

---

## Task Retry Behavior

### Exponential Backoff

| Retry Attempt | Delay | Total Time Elapsed |
|---------------|-------|-------------------|
| Initial | 0s | 0s |
| Retry 1 | 1 min | 1 min |
| Retry 2 | 2 min | 3 min |
| Retry 3 | 4 min | 7 min |

### Retry Triggers
- SendGrid API failure
- Network timeout
- Temporary service unavailability

### Non-Retryable Errors
- User not found
- Template not found
- Invalid email format

---

## Monitoring & Debugging

### Check Celery Worker Status
```bash
# Flower dashboard (optional)
pip install flower
celery -A app.workers.celery_app flower --port=5555

# Check Redis queue
redis-cli LLEN celery

# Monitor Celery logs
tail -f celery_worker.log
```

### Check Task Results
```python
from app.workers.tasks import send_email_task

# Get task result
result = send_email_task.AsyncResult(task_id)
print(result.status)  # PENDING, SUCCESS, FAILURE, RETRY
print(result.result)  # Task return value
```

### Manual Task Execution
```python
from app.workers.tasks import send_email_task, send_weekly_schedule_emails

# Send specific email
send_email_task.delay(email_id=1)

# Trigger weekly emails manually
send_weekly_schedule_emails.delay()

# Process scheduled emails
from app.workers.tasks import process_scheduled_emails
process_scheduled_emails.delay()
```

---

## Configuration Options

### Celery Settings (in `celery_app.py`)

| Setting | Value | Description |
|---------|-------|-------------|
| `task_time_limit` | 300s | Hard timeout per task |
| `task_soft_time_limit` | 240s | Soft timeout (warning) |
| `task_default_retry_delay` | 60s | Initial retry delay |
| `task_max_retries` | 3 | Max retry attempts |
| `worker_prefetch_multiplier` | 1 | One task at a time |

### Periodic Task Schedule

Current schedule (in `celery_app.py`):
```python
beat_schedule = {
    "send-weekly-schedule-emails": {
        "task": "app.workers.tasks.send_weekly_schedule_emails",
        "schedule": 604800.0,  # Every 7 days
    },
}
```

To change to specific day/time:
```python
from celery.schedules import crontab

beat_schedule = {
    "send-weekly-schedule-emails": {
        "task": "app.workers.tasks.send_weekly_schedule_emails",
        "schedule": crontab(hour=9, minute=0, day_of_week="sun"),  # Sunday 9 AM
    },
}
```

---

## Testing

### Unit Test Example
```python
import pytest
from app.workers.tasks import send_email_task

def test_send_email_task_success(db_session, test_user, test_template):
    # Create email
    email = create_test_email(db_session, test_user.id, test_template.id)
    
    # Run task
    result = send_email_task.run(db_session, email.id)
    
    # Assert
    assert result["status"] == "sent"
    assert email.status == "sent"
```

### Integration Test
```bash
# 1. Start all services
# 2. Send test request
curl -X POST "http://localhost:8005/emails/" \
  -H "Content-Type: application/json" \
  -d '{"user_id": 1, "template_id": 1}'

# 3. Check worker logs for processing
# 4. Verify email status
```

---

## Troubleshooting

### Common Issues

**1. Redis Connection Error**
```
Error: Connection refused to localhost:6379
```
**Fix:** Start Redis server
```bash
redis-server
```

**2. Celery Worker Not Processing**
```
Tasks stuck in PENDING
```
**Fix:** Check worker is running and connected to correct broker
```bash
celery -A app.workers.celery_app inspect active
```

**3. Email Task Fails Without Retry**
```
Exception not triggering retry
```
**Fix:** Ensure exception is raised in task (not just logged)

**4. Scheduled Time Not Working**
```
Emails sending immediately
```
**Fix:** Ensure `scheduled_time` is in ISO format with timezone or UTC

---

## Next Steps

- [ ] Add monitoring dashboard (Flower)
- [ ] Implement dead letter queue for failed emails
- [ ] Add rate limiting per user
- [ ] Implement bulk email sending
- [ ] Add email open/click tracking
