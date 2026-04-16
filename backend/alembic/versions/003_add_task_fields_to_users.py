"""
Add task_assigned and task_allocation_sent fields to users table

Revision ID: 003
Revises: 002
Create Date: 2024-01-21 10:00:00.000000

This migration adds the Task Allocation email trigger fields:
- task_assigned: Boolean trigger field — when True, EventEngine sends task allocation email
- task_allocation_sent: Boolean flag to prevent duplicate task allocation emails
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = '003'
down_revision: Union[str, None] = '002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('task_assigned', sa.Boolean(), nullable=False, server_default='false'))
    op.add_column('users', sa.Column('task_allocation_sent', sa.Boolean(), nullable=False, server_default='false'))

    # Add indexes for Event Engine queries
    op.create_index('ix_users_task_assigned', 'users', ['task_assigned'])
    op.create_index('ix_users_task_allocation_sent', 'users', ['task_allocation_sent'])


def downgrade() -> None:
    op.drop_index('ix_users_task_allocation_sent', table_name='users')
    op.drop_index('ix_users_task_assigned', table_name='users')
    op.drop_column('users', 'task_allocation_sent')
    op.drop_column('users', 'task_assigned')
