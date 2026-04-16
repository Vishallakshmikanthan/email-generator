"""
Add performance indexes for Event Engine queries

Revision ID: 002
Revises: 001
Create Date: 2024-01-20 11:00:00.000000

This migration adds database indexes to frequently queried fields:
- User fields for Event Engine filtering
- Email fields for status queries and lookups
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '002'
down_revision: str = '001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # User table indexes for Event Engine queries
    op.create_index('ix_users_review_completed', 'users', ['review_completed'])
    op.create_index('ix_users_course_completed', 'users', ['course_completed'])
    op.create_index('ix_users_offer_status', 'users', ['offer_status'])
    op.create_index('ix_users_review_date', 'users', ['review_date'])
    op.create_index('ix_users_onboarding_completed', 'users', ['onboarding_completed'])

    # User duplication prevention flag indexes
    op.create_index('ix_users_feedback_sent', 'users', ['feedback_sent'])
    op.create_index('ix_users_certificate_sent', 'users', ['certificate_sent'])
    op.create_index('ix_users_offer_sent', 'users', ['offer_sent'])
    op.create_index('ix_users_reminder_sent', 'users', ['reminder_sent'])
    op.create_index('ix_users_first_review_sent', 'users', ['first_review_sent'])

    # Email table indexes for frequent queries
    op.create_index('ix_emails_user_id', 'emails', ['user_id'])
    op.create_index('ix_emails_template_id', 'emails', ['template_id'])
    op.create_index('ix_emails_email_type', 'emails', ['email_type'])
    op.create_index('ix_emails_status', 'emails', ['status'])
    op.create_index('ix_emails_scheduled_time', 'emails', ['scheduled_time'])


def downgrade() -> None:
    # Drop email indexes
    op.drop_index('ix_emails_scheduled_time', table_name='emails')
    op.drop_index('ix_emails_status', table_name='emails')
    op.drop_index('ix_emails_email_type', table_name='emails')
    op.drop_index('ix_emails_template_id', table_name='emails')
    op.drop_index('ix_emails_user_id', table_name='emails')

    # Drop user flag indexes
    op.drop_index('ix_users_first_review_sent', table_name='users')
    op.drop_index('ix_users_reminder_sent', table_name='users')
    op.drop_index('ix_users_offer_sent', table_name='users')
    op.drop_index('ix_users_certificate_sent', table_name='users')
    op.drop_index('ix_users_feedback_sent', table_name='users')

    # Drop user event field indexes
    op.drop_index('ix_users_onboarding_completed', table_name='users')
    op.drop_index('ix_users_review_date', table_name='users')
    op.drop_index('ix_users_offer_status', table_name='users')
    op.drop_index('ix_users_course_completed', table_name='users')
    op.drop_index('ix_users_review_completed', table_name='users')
