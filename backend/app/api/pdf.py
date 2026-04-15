from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.pdf import PDFGenerateRequest, PDFGenerateResponse
from app.services.pdf_service import PDFService
from app.services.user_service import UserService

router = APIRouter(prefix="/generate-pdf", tags=["PDF Generation"])


@router.post("/", response_model=PDFGenerateResponse, status_code=status.HTTP_201_CREATED)
def generate_pdf(request: PDFGenerateRequest, db: Session = Depends(get_db)):
    user = UserService.get_user_by_id(db, request.user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    valid_types = ["offer_letter", "certificate", "task"]
    if request.type not in valid_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid PDF type. Valid types: {', '.join(valid_types)}"
        )
    
    try:
        user_data = {
            "name": user.name,
            "email": user.email
        }
        
        file_path = PDFService.generate_pdf(request.type, user_data)
        
        return PDFGenerateResponse(file_path=file_path)
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate PDF: {str(e)}"
        )
