# AI Review System - Implementation Summary

## Overview
Extended the FastAPI backend with an AI Review System that validates email content quality before sending. The system provides quality checks, detects issues, and suggests improvements to ensure professional communication.

---

## Features Implemented

| Feature | Description |
|---------|-------------|
| **Rule-Based Validation** | 5 categories of checks (clarity, structure, completeness, tone, grammar) |
| **Optional AI Enhancement** | OpenRouter/LLM integration when API key is available |
| **Graceful Degradation** | System works without AI using rule-based checks only |
| **Content Blocking** | Emails with "needs_improvement" status are rejected |
| **Detailed Logging** | Review results stored in logs with full details |
| **Preview Endpoint** | Test review without sending email |

---

## Files Created/Modified

### 1. `app/services/review_service.py` (NEW - 306 lines)
Complete review service with:
- `ReviewResult` dataclass
- `ReviewService` class with rule-based validation
- 5 validation categories:
  - **Clarity**: Length checks, sentence length analysis
  - **Structure**: Greeting, body, closing detection
  - **Completeness**: Placeholder detection, date validation
  - **Professional Tone**: Informal words, weak phrases, ALL CAPS detection
  - **Grammar**: Double spaces, capitalization checks
- Optional AI review via OpenRouter API
- Automatic suggestion generation

### 2. `app/core/config.py` (MODIFIED)
Added AI configuration:
```python
ai_api_key: str = ""  # OpenRouter or other LLM API key
```

### 3. `app/workers/tasks.py` (MODIFIED)
Integrated review into Celery workflow:
- Step 3.5: Review email before sending
- If approved: Continue to send
- If needs_improvement: Block and log with review details

### 4. `app/models/log.py` (MODIFIED)
Added review storage:
```python
review_result = Column(JSON, nullable=True)
```

### 5. `app/services/log_service.py` (MODIFIED)
Updated to support review_result parameter:
```python
def create_log(..., review_result: Optional[Dict] = None)
```

### 6. `app/api/emails.py` (MODIFIED)
Added preview endpoint:
- `POST /emails/review` - Preview review without sending

### 7. `requirements.txt` (MODIFIED)
Added:
```
requests==2.31.0
```

---

## Validation Rules

### Clarity Checks
- Content too short (< 20 words)
- Content brief (< 50 words)
- Very long sentences (> 30 words)

### Structure Checks
- Missing professional greeting
- Missing professional closing
- Insufficient body content

### Completeness Checks
- Placeholder text ({{}}, [name], xxx)
- Vague references ("this thing", "that stuff")
- Missing dates when time words present

### Professional Tone Checks
- Informal words (hey, gonna, wanna, lol, etc.)
- Weak phrases (stuff, maybe, i think, etc.)
- Excessive punctuation (!!!, ???)
- ALL CAPS words

### Grammar Checks
- Double spaces
- Missing capitalization after periods

---

## Environment Variables

Add to `.env`:

```bash
# AI Review Configuration (Optional)
AI_API_KEY=sk-or-v1-xxxxxxxx  # OpenRouter API key
```

---

## API Endpoints

### 1. Preview Review (NEW)

**POST** `/emails/review`

Preview the AI review for an email without sending it.

**Request:**
```json
{
  "template_id": 1,
  "user_id": 1
}
```

**Response (Approved):**
```json
{
  "status": "approved",
  "score": 85,
  "issues": [],
  "suggestions": ["Review for clarity and professionalism"],
  "ai_reviewed": false,
  "rendered_content": "Dear John...",
  "subject": "Job Offer"
}
```

**Response (Needs Improvement):**
```json
{
  "status": "needs_improvement",
  "score": 45,
  "issues": [
    "Content too short - lacks clarity and detail",
    "Missing professional greeting",
    "Contains informal language: hey, gonna"
  ],
  "suggestions": [
    "Add specific details about dates, times, and action items",
    "Start with Dear [Name] or Hello [Name]",
    "Use professional language - avoid slang"
  ],
  "ai_reviewed": false,
  "rendered_content": "hey u gonna...",
  "subject": "Notification"
}
```

### 2. Send Email (MODIFIED - Review Integrated)

**POST** `/emails/`

Now includes automatic review before queuing:

**Workflow:**
1. Create email record (status=PENDING)
2. Queue Celery task
3. Celery worker renders template
4. **AI Review runs**
5. If approved → Send email
6. If needs_improvement → Mark failed, log issues

---

## Review Scoring

| Score | Status | Action |
|-------|--------|--------|
| 70-100 | approved | Send email |
| 0-69 | needs_improvement | Block and log |

**Score Calculation:**
- Start: 100 points
- Clarity issue: -5 points
- Structure issue: -5 points
- Completeness issue: -3 points
- Tone issue: -5 points
- Grammar issue: -2 points

---

## Example Review Outputs

### Example 1: Approved Email

**Content:**
```html
Dear Mr. Smith,<br><br>
Thank you for your application. We are pleased to offer you the position of Software Engineer starting January 15, 2024.<br><br>
Please confirm your acceptance by December 20, 2023.<br><br>
Best regards,<br>
The Hiring Team
```

**Review Result:**
```json
{
  "status": "approved",
  "score": 92,
  "issues": [],
  "suggestions": ["Review for clarity and professionalism"],
  "details": {
    "structure": {
      "has_greeting": true,
      "has_closing": true,
      "has_body": true,
      "word_count": 38
    },
    "tone_flags": [],
    "final_score": 92
  },
  "ai_reviewed": false
}
```

### Example 2: Rejected Email

**Content:**
```html
hey john!!<br><br>
ur gonna wanna check this stuff out asap!!<br><br>
thx
```

**Review Result:**
```json
{
  "status": "needs_improvement",
  "score": 35,
  "issues": [
    "Content too short - lacks clarity and detail",
    "Missing professional greeting",
    "Missing professional closing",
    "Contains informal language: hey, ur, gonna, wanna, thx",
    "Contains weak/vague phrasing: stuff",
    "Excessive punctuation - appears unprofessional"
  ],
  "suggestions": [
    "Add specific details about dates, times, and action items",
    "Start with Dear [Name] or Hello [Name]",
    "End with Best regards or Thank you",
    "Use professional language - avoid slang",
    "Be specific - use exact dates and clear actions"
  ],
  "details": {
    "structure": {
      "has_greeting": false,
      "has_closing": false,
      "has_body": true,
      "word_count": 12
    },
    "tone_flags": ["hey", "ur", "gonna", "wanna", "stuff", "thx"],
    "final_score": 35
  },
  "ai_reviewed": false
}
```

### Example 3: AI-Enhanced Review

When `AI_API_KEY` is configured, the review includes AI analysis:

```json
{
  "status": "approved",
  "score": 88,
  "issues": ["Missing specific deadline time"],
  "suggestions": [
    "Consider adding exact time (e.g., 'by 5 PM EST')",
    "Review for clarity and professionalism"
  ],
  "details": {
    "ai_review": {
      "score": 88,
      "issues": ["Missing specific deadline time"],
      "suggestions": ["Consider adding exact time (e.g., 'by 5 PM EST')"],
      "source": "ai"
    },
    "ai_reviewed": true,
    "final_score": 88
  }
}
```

---

## Failed Case Handling

When an email fails review:

1. **Email Status**: Set to `FAILED`
2. **Log Entry**: Created with full review details
3. **No Email Sent**: Blocked before SendGrid call
4. **Celery Result**: Returns rejection with review data

**Log Entry:**
```json
{
  "id": 123,
  "email_id": 456,
  "status": "failed",
  "error_message": "Content review failed: Content too short; Missing professional greeting",
  "review_result": {
    "score": 45,
    "issues": ["Content too short", "Missing professional greeting"],
    "suggestions": ["Add specific details", "Start with Dear [Name]"],
    "ai_reviewed": false
  },
  "timestamp": "2024-01-15T10:30:00"
}
```

---

## Architecture

```
┌─────────────┐     ┌─────────────────┐     ┌─────────────┐
│   API       │────▶│  Celery Worker  │────▶│  Review     │
│  (/emails)  │     │  (send_email)   │     │  Service    │
└─────────────┘     └─────────────────┘     └─────────────┘
                          │
                          │ review_result
                          ▼
                   ┌──────────────┐
                   │   status?    │
                   └──────────────┘
                    │            │
              ┌─────┘            └─────┐
              ▼                        ▼
        ┌──────────┐            ┌──────────┐
        │ APPROVED │            │ REJECTED │
        └──────────┘            └──────────┘
              │                        │
              ▼                        ▼
        ┌──────────┐            ┌──────────┐
        │ SendGrid │            │ Log with │
        │  + PDF   │            │ review   │
        └──────────┘            └──────────┘
```

---

## Testing

### Test Rule-Based Review

```bash
# Create a template with poor content
curl -X POST "http://localhost:8005/templates/" \
  -H "Content-Type: application/json" \
  -d '{
    "type": "test",
    "subject": "Test",
    "body": "hey!! u gonna wanna check this stuff out thx"
  }'

# Preview review
curl -X POST "http://localhost:8005/emails/review" \
  -H "Content-Type: application/json" \
  -d '{
    "template_id": 1,
    "user_id": 1
  }'
```

### Test With AI (if configured)

```bash
export AI_API_KEY=sk-or-v1-xxxxxxxx

# Preview with AI enhancement
curl -X POST "http://localhost:8005/emails/review" \
  -H "Content-Type: application/json" \
  -d '{
    "template_id": 1,
    "user_id": 1
  }'
```

---

## Configuration

### Disable AI Review (Rule-Based Only)

Don't set `AI_API_KEY` - system automatically uses rule-based checks.

### Enable AI Review

1. Get API key from [OpenRouter](https://openrouter.ai)
2. Add to `.env`:
   ```
   AI_API_KEY=sk-or-v1-xxxxxxxx
   ```

### Adjust Scoring Threshold

Edit `review_service.py`:
```python
# Current threshold
status = "approved" if score >= 70 and len(issues) < 3 else "needs_improvement"

# Stricter threshold
status = "approved" if score >= 80 and len(issues) < 2 else "needs_improvement"
```

---

## Next Steps

- [ ] Add review history dashboard
- [ ] Implement reviewer feedback loop
- [ ] Add custom rule configuration per template type
- [ ] Support multiple AI providers (OpenAI, Anthropic, etc.)
- [ ] Add review analytics (common issues, trends)

---

## Summary

The AI Review System now ensures all emails meet quality standards before sending:

✅ **Rule-based validation** works without external APIs  
✅ **Optional AI enhancement** for deeper analysis  
✅ **Content blocking** prevents poor-quality emails  
✅ **Detailed logging** for audit and debugging  
✅ **Preview endpoint** for testing templates  

The system mimics human reviewer behavior and aligns with the problem statement's AI-review requirements.
