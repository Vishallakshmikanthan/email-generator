from jinja2 import Template as JinjaTemplate
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.models.template import Template
from app.schemas.template import TemplateCreate, TemplateUpdate


class TemplateService:
    @staticmethod
    def create_template(db: Session, template_data: TemplateCreate) -> Template:
        db_template = Template(
            type=template_data.type,
            subject=template_data.subject,
            body=template_data.body
        )
        db.add(db_template)
        db.commit()
        db.refresh(db_template)
        return db_template

    @staticmethod
    def get_templates(db: Session, skip: int = 0, limit: int = 100) -> list[Template]:
        return db.query(Template).offset(skip).limit(limit).all()

    @staticmethod
    def get_template_by_id(db: Session, template_id: int) -> Template | None:
        return db.query(Template).filter(Template.id == template_id).first()

    @staticmethod
    def update_template(db: Session, template_id: int, template_data: TemplateUpdate) -> Template:
        template = db.query(Template).filter(Template.id == template_id).first()
        if not template:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Template not found"
            )
        update_data = template_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(template, field, value)
        db.commit()
        db.refresh(template)
        return template

    @staticmethod
    def delete_template(db: Session, template_id: int) -> None:
        template = db.query(Template).filter(Template.id == template_id).first()
        if not template:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Template not found"
            )
        db.delete(template)
        db.commit()

    @staticmethod
    def render_template(template_body: str, data: dict) -> str:
        jinja_template = JinjaTemplate(template_body)
        return jinja_template.render(**data)
