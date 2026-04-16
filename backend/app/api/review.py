from typing import Any, Dict, Optional
from fastapi import APIRouter
from pydantic import BaseModel

from app.services.review_service import ReviewService
from app.services.template_service import TemplateService

router = APIRouter(prefix="/review-email", tags=["AI Review"])


class ReviewEmailRequest(BaseModel):
    template_body: str
    subject: Optional[str] = ""
    user_data: Dict[str, Any] = {}


class ReviewEmailResponse(BaseModel):
    status: str
    score: int
    issues: list[str]
    suggestions: list[str]
    ai_reviewed: bool
    rendered_content: str


@router.post("/", response_model=ReviewEmailResponse)
def review_email_content(request: ReviewEmailRequest):
    """
    Review email content quality without sending.
    Renders the template with user_data, then runs AI/rule-based checks.
    Returns: approved / needs_improvement with issues and suggestions.
    """
    rendered = TemplateService.render_template(request.template_body, request.user_data)
    result = ReviewService.review_email(rendered, subject=request.subject or "")

    return ReviewEmailResponse(
        status=result.status,
        score=result.score,
        issues=result.issues,
        suggestions=result.suggestions,
        ai_reviewed=result.ai_reviewed,
        rendered_content=rendered,
    )
