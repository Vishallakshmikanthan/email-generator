from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.database import engine, Base
from app.api import users, templates, emails, logs, pdf, review, bulk

settings = get_settings()

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(users.router)
app.include_router(templates.router)
app.include_router(emails.router)
app.include_router(logs.router)
app.include_router(pdf.router)
app.include_router(review.router)
app.include_router(bulk.router)


@app.get("/health")
def health_check():
    return {"status": "healthy"}
