import os
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors

PDF_DIR = "generated_pdfs"


class PDFService:
    @staticmethod
    def _ensure_dir():
        if not os.path.exists(PDF_DIR):
            os.makedirs(PDF_DIR)

    @staticmethod
    def _sanitize_filename(name: str) -> str:
        return name.replace(" ", "_").replace("/", "_").replace("\\", "_")

    @staticmethod
    def _create_base_pdf(filename: str, title: str, content_items: list):
        PDFService._ensure_dir()
        filepath = os.path.join(PDF_DIR, filename)
        
        doc = SimpleDocTemplate(
            filepath,
            pagesize=letter,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=18
        )
        
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            spaceAfter=30,
            alignment=1
        )
        body_style = ParagraphStyle(
            'CustomBody',
            parent=styles['BodyText'],
            fontSize=12,
            spaceAfter=12
        )
        footer_style = ParagraphStyle(
            'CustomFooter',
            parent=styles['Normal'],
            fontSize=10,
            textColor=colors.grey,
            alignment=1
        )
        
        story = []
        
        story.append(Paragraph(title, title_style))
        story.append(Spacer(1, 0.3*inch))
        
        for item in content_items:
            story.append(Paragraph(item, body_style))
            story.append(Spacer(1, 0.1*inch))
        
        story.append(Spacer(1, 0.5*inch))
        story.append(Paragraph(f"Generated on {datetime.now().strftime('%B %d, %Y')}", footer_style))
        
        doc.build(story)
        return filepath

    @staticmethod
    def generate_offer_letter(user_data: dict) -> str:
        name = user_data.get("name", "Candidate")
        email = user_data.get("email", "")
        date = datetime.now().strftime("%B %d, %Y")
        
        filename = f"{PDFService._sanitize_filename(name)}_Offer_Letter.pdf"
        
        content = [
            f"Dear {name},",
            "",
            "We are pleased to offer you a position at our company. After careful consideration of your qualifications and experience, we believe you will be a valuable addition to our team.",
            "",
            "This offer includes:",
            "• Competitive salary package",
            "• Comprehensive health benefits",
            "• Professional development opportunities",
            "• Flexible work arrangements",
            "",
            "We look forward to welcoming you aboard. Please confirm your acceptance by responding to this letter.",
            "",
            "Sincerely,",
            "The Hiring Team"
        ]
        
        return PDFService._create_base_pdf(filename, "OFFER LETTER", content)

    @staticmethod
    def generate_certificate(user_data: dict) -> str:
        name = user_data.get("name", "Participant")
        course = user_data.get("course", "Professional Development")
        date = datetime.now().strftime("%B %d, %Y")
        
        filename = f"{PDFService._sanitize_filename(name)}_Certificate.pdf"
        
        content = [
            "This is to certify that",
            "",
            f"<b>{name}</b>",
            "",
            f"has successfully completed the {course} program.",
            "",
            "This certificate recognizes the dedication, effort, and accomplishment demonstrated throughout the course. The recipient has met all requirements and demonstrated proficiency in the subject matter.",
            "",
            f"Completed on: {date}",
            "",
            "Congratulations on your achievement!"
        ]
        
        return PDFService._create_base_pdf(filename, "CERTIFICATE OF COMPLETION", content)

    @staticmethod
    def generate_task_pdf(user_data: dict) -> str:
        name = user_data.get("name", "Team Member")
        task = user_data.get("task", "Assigned Project")
        deadline = user_data.get("deadline", "To be determined")
        
        filename = f"{PDFService._sanitize_filename(name)}_Task_Assignment.pdf"
        
        content = [
            f"Assigned to: <b>{name}</b>",
            "",
            f"Task: <b>{task}</b>",
            "",
            f"Deadline: {deadline}",
            "",
            "Task Description:",
            "You are hereby assigned to the above task. Please review all requirements carefully and ensure timely completion. This assignment is important to our project timeline and success.",
            "",
            "Responsibilities:",
            "• Complete all assigned tasks by the specified deadline",
            "• Maintain regular communication with the project lead",
            "• Report any blockers or challenges immediately",
            "• Deliver quality work that meets our standards",
            "",
            "If you have any questions about this assignment, please reach out to your supervisor."
        ]
        
        return PDFService._create_base_pdf(filename, "TASK ASSIGNMENT", content)

    @staticmethod
    def generate_pdf(pdf_type: str, user_data: dict) -> str:
        generators = {
            "offer_letter": PDFService.generate_offer_letter,
            "certificate": PDFService.generate_certificate,
            "task": PDFService.generate_task_pdf
        }
        
        generator = generators.get(pdf_type)
        if not generator:
            raise ValueError(f"Invalid PDF type: {pdf_type}. Valid types: {list(generators.keys())}")
        
        return generator(user_data)
