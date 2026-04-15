from fastapi import FastAPI

from app.core.config import get_settings
from app.core.database import engine, Base
from app.api import users, templates, emails, logs, pdf

settings = get_settings()

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    version="1.0.0"
)

app.include_router(users.router)
app.include_router(templates.router)
app.include_router(emails.router)
app.include_router(logs.router)
app.include_router(pdf.router)


@app.get("/health")
def health_check():
    return {"status": "healthy"}
