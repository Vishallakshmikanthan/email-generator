"""
AI Review Service for email content validation.
Provides quality checks before sending emails.
"""
import re
import json
import logging
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict

from app.core.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

# Informal words to flag in professional emails
INFORMAL_WORDS = {
    "hey", "yo", "sup", "wassup", "gonna", "wanna", "gotta",
    "kinda", "sorta", "dunno", "lemme", "gimme", "aint",
    "cuz", "cause", "yeah", "nah", "ok", "k", "thx", "pls",
    "u", "ur", "r", "b4", "l8r", "msg", "np", "ttyl",
    "btw", "fyi", "imo", "imho", "asap", "eta", "lol", "haha"
}

# Weak/vague phrases
WEAK_PHRASES = {
    "stuff", "things", "something", "anything", "whatever",
    "maybe", "perhaps", "i think", "i guess", "not sure",
    "as soon as possible", "at some point", "eventually"
}

@dataclass
class ReviewResult:
    status: str
    score: int
    issues: List[str]
    suggestions: List[str]
    details: Dict[str, Any]
    ai_reviewed: bool

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class ReviewService:
    """Service for reviewing email content quality."""

    @staticmethod
    def review_email(content: str, subject: str = "") -> ReviewResult:
        """Review email content and return quality assessment."""
        logger.info("Starting email content review")

        issues = []
        suggestions = []
        details = {}
        score = 100
        ai_reviewed = False

        clean_content = ReviewService._clean_html(content)
        full_text = f"{subject} {clean_content}".lower()

        # 1. CLARITY CHECK
        clarity_issues = ReviewService._check_clarity(clean_content)
        if clarity_issues:
            issues.extend(clarity_issues)
            score -= len(clarity_issues) * 5

        # 2. STRUCTURE CHECK
        structure_issues, structure_details = ReviewService._check_structure(clean_content)
        if structure_issues:
            issues.extend(structure_issues)
            score -= len(structure_issues) * 5
        details["structure"] = structure_details

        # 3. COMPLETENESS CHECK
        completeness_issues = ReviewService._check_completeness(clean_content)
        if completeness_issues:
            issues.extend(completeness_issues)
            score -= len(completeness_issues) * 3

        # 4. PROFESSIONAL TONE CHECK
        tone_issues, tone_details = ReviewService._check_professional_tone(full_text)
        if tone_issues:
            issues.extend(tone_issues)
            score -= len(tone_issues) * 5
        details["tone_flags"] = tone_details

        # 5. GRAMMAR CHECK (Basic)
        grammar_issues = ReviewService._check_grammar(clean_content)
        if grammar_issues:
            issues.extend(grammar_issues)
            score -= len(grammar_issues) * 2

        # 6. AI ENHANCEMENT (Optional - if API key available)
        if settings.ai_api_key:
            try:
                ai_result = ReviewService._ai_review(content, subject)
                if ai_result:
                    ai_reviewed = True
                    if ai_result.get("issues"):
                        issues.extend(ai_result["issues"])
                    if ai_result.get("suggestions"):
                        suggestions.extend(ai_result["suggestions"])
                    score = min(score, ai_result.get("score", score))
                    details["ai_review"] = ai_result
            except Exception as e:
                logger.warning(f"AI review failed, using rule-based only: {e}")

        score = max(0, min(100, score))

        if not suggestions:
            suggestions = ReviewService._generate_suggestions(issues)

        status = "approved" if score >= 70 and len(issues) < 3 else "needs_improvement"
        details["final_score"] = score

        logger.info(f"Review complete: status={status}, score={score}")

        return ReviewResult(
            status=status,
            score=score,
            issues=issues,
            suggestions=suggestions,
            details=details,
            ai_reviewed=ai_reviewed
        )

    @staticmethod
    def _clean_html(html: str) -> str:
        """Remove HTML tags and return plain text."""
        text = re.sub(r"<[^>]+>", "", html)
        text = text.replace("&nbsp;", " ").replace("&lt;", "<").replace("&gt;", ">")
        text = text.replace("&amp;", "&").replace("&quot;", '"')
        return text.strip()

    @staticmethod
    def _check_clarity(content: str) -> List[str]:
        """Check for clarity issues."""
        issues = []
        word_count = len(content.split())

        if word_count < 20:
            issues.append("Content too short - lacks clarity and detail")
        elif word_count < 50:
            issues.append("Content brief - consider adding more context")

        # Check for very long sentences
        sentences = re.split(r"[.!?]+", content)
        long_sentences = [s for s in sentences if len(s.split()) > 30]
        if len(long_sentences) > 2:
            issues.append("Contains very long sentences - may be hard to read")

        return issues

    @staticmethod
    def _check_structure(content: str) -> tuple:
        """Check email structure (greeting, body, closing)."""
        issues = []
        details = {"has_greeting": False, "has_closing": False, "has_body": False}

        # Check for greeting
        greetings = ["dear", "hello", "hi", "good morning", "good afternoon", "good evening", "to"]
        first_line = content[:100].lower()
        details["has_greeting"] = any(g in first_line for g in greetings)

        if not details["has_greeting"]:
            issues.append("Missing professional greeting")

        # Check for closing
        closings = ["regards", "sincerely", "best", "thanks", "thank you", "cheers"]
        last_lines = content[-200:].lower()
        details["has_closing"] = any(c in last_lines for c in closings)

        if not details["has_closing"]:
            issues.append("Missing professional closing")

        # Check body
        body_words = len(content.split())
        details["has_body"] = body_words > 10
        details["word_count"] = body_words

        if not details["has_body"]:
            issues.append("Body content insufficient")

        return issues, details

    @staticmethod
    def _check_completeness(content: str) -> List[str]:
        """Check for missing key fields or incomplete information."""
        issues = []
        lower_content = content.lower()

        # Check for placeholder text
        placeholders = ["{{", "}}", "[name]", "[date]", "xxx", "yyy", "______"]
        for placeholder in placeholders:
            if placeholder in content:
                issues.append(f"Contains placeholder text: {placeholder}")

        # Check for vague references
        if "this thing" in lower_content or "that stuff" in lower_content:
            issues.append("Vague references - be specific")

        # Check for missing dates in time-sensitive emails
        time_words = ["deadline", "due", "by", "schedule", "date"]
        if any(w in lower_content for w in time_words):
            date_pattern = r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* \d{1,2}\b"
            if not re.search(date_pattern, lower_content):
                issues.append("Mentions time but no specific date found")

        return issues

    @staticmethod
    def _check_professional_tone(text: str) -> tuple:
        """Check for unprofessional language."""
        issues = []
        flags = []

        # Check informal words
        found_informal = [word for word in INFORMAL_WORDS if word in text]
        if found_informal:
            issues.append(f"Contains informal language: {', '.join(found_informal[:3])}")
            flags.extend(found_informal)

        # Check weak phrases
        found_weak = [phrase for phrase in WEAK_PHRASES if phrase in text]
        if found_weak:
            issues.append(f"Contains weak/vague phrasing: {', '.join(found_weak[:2])}")
            flags.extend(found_weak)

        # Check excessive punctuation
        if re.search(r"[!?]{3,}", text):
            issues.append("Excessive punctuation - appears unprofessional")

        # Check ALL CAPS
        caps_words = re.findall(r"\b[A-Z]{4,}\b", text)
        if caps_words:
            issues.append("Contains words in ALL CAPS - appears aggressive")

        return issues, flags

    @staticmethod
    def _check_grammar(content: str) -> List[str]:
        """Basic grammar checks."""
        issues = []

        if "  " in content:
            issues.append("Contains double spaces")

        # Check lowercase after period
        sentences = re.split(r"[.!?] +", content)
        for sent in sentences[1:]:
            if sent and sent[0].islower() and sent[0].isalpha():
                issues.append("Sentence not capitalized")
                break

        return issues

    @staticmethod
    def _generate_suggestions(issues):
        suggestions = []
        text = ' '.join(issues).lower()
        if 'short' in text or 'brief' in text:
            suggestions.append('Add specific details about dates, times, and action items')
        if 'greeting' in text:
            suggestions.append('Start with Dear [Name] or Hello [Name]')
        if 'closing' in text:
            suggestions.append('End with Best regards or Thank you')
        if 'informal' in text:
            suggestions.append('Use professional language - avoid slang')
        if 'vague' in text or 'weak' in text:
            suggestions.append('Be specific - use exact dates and clear actions')
        if not suggestions:
            suggestions.append('Review for clarity and professionalism')
        return suggestions[:5]

    @staticmethod
    def _ai_review(content, subject):
        if not settings.ai_api_key:
            return None
        try:
            import requests
            prompt = f"""Review this email. Respond in JSON:
Subject: {subject}
Content: {content[:1000]}
Return: {{'score': 0-100, 'issues': [], 'suggestions': []}}"""
            response = requests.post(
                'https://openrouter.ai/api/v1/chat/completions',
                headers={'Authorization': f'Bearer {settings.ai_api_key}', 'Content-Type': 'application/json'},
                json={'model': 'anthropic/claude-3-haiku', 'messages': [{'role': 'user', 'content': prompt}], 'temperature': 0.3, 'max_tokens': 500},
                timeout=10
            )
            if response.status_code == 200:
                result = response.json()
                ai_content = result['choices'][0]['message']['content']
                try:
                    ai_data = json.loads(ai_content)
                except:
                    import re
                    m = re.search(r'```json(.+?)```', ai_content, re.DOTALL)
                    ai_data = json.loads(m.group(1)) if m else None
                if ai_data:
                    return {'score': ai_data.get('score', 80), 'issues': ai_data.get('issues', []), 'suggestions': ai_data.get('suggestions', []), 'source': 'ai'}
        except Exception as e:
            logger.warning(f'AI review failed: {e}')
        return None
