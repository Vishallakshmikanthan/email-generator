from pydantic import BaseModel


class PDFGenerateRequest(BaseModel):
    user_id: int
    type: str


class PDFGenerateResponse(BaseModel):
    file_path: str
