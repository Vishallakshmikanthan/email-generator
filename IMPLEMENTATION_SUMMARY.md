# PDF Email Integration - Implementation Summary

## Overview
Extended the FastAPI backend to integrate PDF generation with the email system, enabling automated emails with dynamically generated attachments.

---

## Changes Made

### 1. Updated `services/email_service.py`

#### New Imports
- `base64` - For encoding file attachments
- `os` - For file operations
- `Attachment, FileContent, FileName, FileType, Disposition` - SendGrid helpers
- `PDFService` - PDF generation service

#### New Constants
```python
PDF_ATTACHMENT_TYPES = {
    "offer_letter": "generate_offer_letter",
    "certificate": "generate_certificate",
    "task": "generate_task_pdf"
}
```

#### Modified `send_email()` Method
- Added `attachment_path` parameter (optional)
- Reads file, encodes with base64
- Attaches to SendGrid message with proper MIME type
- Gracefully continues if attachment fails

#### New Helper Methods

**`_build_template_data(user, template)`**
- Enhanced to include template-specific fields:
  - `offer_letter`: adds `position`, `start_date`
  - `certificate`: adds `course`, `completion_date`
  - `task`: adds `task`, `deadline`

**`_generate_attachment_if_needed(template, user_data)`**
- Checks if template type requires PDF
- Calls appropriate PDF generator from PDFService
- Returns file path or None on failure

#### Enhanced `create_and_send_email()` Workflow

**Step 1:** Fetch user + template  
**Step 2:** Render template content  
**Step 3:** Check template type → decide attachment  
**Step 4:** Generate PDF if needed (using `PDFService`)  
**Step 5:** Send email with/without attachment  
**Step 6:** Update DB status, sent_time, attachment_path  
**Step 7:** Create log entry  

#### Error Handling
- **PDF fails**: Still attempts email (without attachment), logs warning
- **Email fails**: Sets status = failed, logs error

---

### 2. API Endpoint (`api/emails.py`)

**No changes needed** - already thin and delegates to service.

```python
@router.post("/", response_model=EmailSendResponse, status_code=status.HTTP_201_CREATED)
def create_email(email: EmailCreate, db: Session = Depends(get_db)):
    return EmailService.create_and_send_email(db, email)
```

---

### 3. Database Model (`models/email.py`)

**No changes needed** - `attachment_path` field already exists:

```python
attachment_path = Column(String(500), nullable=True)
```

---

### 4. Schemas (`schemas/email.py`)

**No changes needed** - `attachment_path` already in response:

```python
class EmailResponse(BaseModel):
    ...
    attachment_path: Optional[str]
```

---

## Example Request

### Send Offer Letter Email (with PDF Attachment)

```bash
curl -X POST "http://localhost:8000/emails/" \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": 1,
    "template_id": 1
  }'
```

### Prerequisites

**Template must exist with type "offer_letter":**

```bash
curl -X POST "http://localhost:8000/templates/" \
  -H "Content-Type: application/json" \
  -d '{
    "type": "offer_letter",
    "subject": "Congratulations! Job Offer",
    "body": "Dear {{name}},<br><br>We are pleased to offer you the position of {{position}} starting {{start_date}}."
  }'
```

---

## Workflow Explanation

### Scenario 1: Offer Letter Email

```
User Request: POST /emails/ (user_id=1, template_id=1)
                    ↓
Template Type: "offer_letter"
                    ↓
PDFService.generate_offer_letter() → Offer_Letter.pdf
                    ↓
SendGrid Email with PDF attachment
                    ↓
DB: status=SENT, attachment_path="generated_pdfs/Offer_Letter.pdf"
                    ↓
Log: "Email sent successfully with attachment: Offer_Letter.pdf"
```

### Scenario 2: Reminder Email (No Attachment)

```
User Request: POST /emails/ (user_id=1, template_id=2)
                    ↓
Template Type: "reminder" (not in PDF_ATTACHMENT_TYPES)
                    ↓
No PDF generated
                    ↓
SendGrid Email without attachment
                    ↓
DB: status=SENT, attachment_path=null
                    ↓
Log: "Email sent successfully"
```

### Scenario 3: PDF Generation Fails

```
User Request: POST /emails/ (user_id=1, template_id=1)
                    ↓
Template Type: "offer_letter"
                    ↓
PDFService.generate_offer_letter() → FAILS
                    ↓
Log warning: "PDF generation failed for template type: offer_letter"
                    ↓
SendGrid Email WITHOUT attachment (graceful degradation)
                    ↓
DB: status=SENT, attachment_path=null
                    ↓
Log: "Email sent successfully"
```

---

## Email Type to PDF Mapping

| Template Type | PDF Generator Method | File Generated |
|---------------|---------------------|----------------|
| `offer_letter` | `generate_offer_letter()` | `{Name}_Offer_Letter.pdf` |
| `certificate` | `generate_certificate()` | `{Name}_Certificate.pdf` |
| `task` | `generate_task_pdf()` | `{Name}_Task_Assignment.pdf` |
| `review_feedback` | No attachment | - |
| `schedule` | No attachment | - |
| `reminder` | No attachment | - |
| `hold` | No attachment | - |
| Other | No attachment | - |

---

## Response Examples

### Success with Attachment

```json
{
  "id": 1,
  "user_id": 1,
  "template_id": 1,
  "status": "sent",
  "scheduled_time": null,
  "sent_time": "2024-01-15T10:30:00",
  "attachment_path": "generated_pdfs/John_Doe_Offer_Letter.pdf",
  "message": "Email sent successfully with PDF attachment"
}
```

### Success without Attachment

```json
{
  "id": 2,
  "user_id": 1,
  "template_id": 3,
  "status": "sent",
  "scheduled_time": null,
  "sent_time": "2024-01-15T10:35:00",
  "attachment_path": null,
  "message": "Email sent successfully"
}
```

---

## Architecture

```
┌─────────────┐     ┌──────────────────┐     ┌─────────────┐
│   API Layer │────▶│  EmailService    │────▶│  Database   │
│  /emails    │     │  (orchestrates)  │     │  (Email)    │
└─────────────┘     └──────────────────┘     └─────────────┘
                            │
              ┌─────────────┼─────────────┐
              ▼             ▼             ▼
        ┌──────────┐  ┌──────────┐  ┌──────────┐
        │Template  │  │PDFService│  │LogService│
        │Service   │  │          │  │          │
        └──────────┘  └──────────┘  └──────────┘
                            │
                            ▼
                    ┌──────────────┐
                    │  SendGrid    │
                    │  (with PDF)  │
                    └──────────────┘
```

---

## Key Design Decisions

1. **Service-Oriented**: All logic in `EmailService`, API remains thin
2. **Graceful Degradation**: Email sends even if PDF fails
3. **Template-Driven**: PDF generation based on `template.type` field
4. **Configurable Mapping**: `PDF_ATTACHMENT_TYPES` dictionary for easy extension
5. **Comprehensive Logging**: Both success and failure scenarios logged

---

## Next Steps (Future Enhancements)

- Add scheduler for automated email sending
- Implement bulk sending with batch processing
- Add support for multiple attachments
- Add email preview endpoint (see rendered email + PDF before sending)
