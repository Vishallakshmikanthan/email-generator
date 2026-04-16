"""
Add Event Engine fields to users table

Revision ID: 001
Revises: 
Create Date: 2024-01-20 10:00:00.000000

This migration adds fields required for the autonomous Event Engine:
- Event monitoring fields: review_completed, course_completed, offer_status, review_date
- Duplication prevention flags: feedback_sent, certificate_sent, offer_sent, reminder_sent
- Timestamps: created_at, updated_at
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Event monitoring fields
    op.add_column('users', sa.Column('review_completed', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('users', sa.Column('course_completed', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('users', sa.Column('offer_status', sa.String(length=50), nullable=False, server_default=''))
    op.add_column('users', sa.Column('review_date', sa.DateTime(), nullable=True))
    op.add_column('users', sa.Column('onboarding_completed', sa.Boolean(), nullable=False, server_default='false'))

    # Scheduling fields
    op.add_column('users', sa.Column('timezone', sa.String(length=50), nullable=False, server_default='UTC'))
    op.add_column('users', sa.Column('time_slot', sa.String(length=50), nullable=True))

    # Duplication prevention flags
    op.add_column('users', sa.Column('feedback_sent', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('users', sa.Column('certificate_sent', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('users', sa.Column('offer_sent', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('users', sa.Column('reminder_sent', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('users', sa.Column('first_review_sent', sa.Boolean(), nullable=False, server_default='false'))

    # Timestamps
    op.add_column('users', sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')))
    op.add_column('users', sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')))


def downgrade() -> None:
    # Remove timestamps
    op.drop_column('users', 'updated_at')
    op.drop_column('users', 'created_at')

    # Remove duplication prevention flags
    op.drop_column('users', 'first_review_sent')
    op.drop_column('users', 'reminder_sent')
    op.drop_column('users', 'offer_sent')
    op.drop_column('users', 'certificate_sent')
    op.drop_column('users', 'feedback_sent')

    # Remove scheduling fields
    op.drop_column('users', 'time_slot')
    op.drop_column('users', 'timezone')

    # Remove event monitoring fields
    op.drop_column('users', 'onboarding_completed')
    op.drop_column('users', 'review_date')
    op.drop_column('users', 'offer_status')
    op.drop_column('users', 'course_completed')
    op.drop_column('users', 'review_completed')
