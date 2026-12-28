"""Phase 5 intelligence: search templates, Smart Deal Score details, Telegram delivery.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-28 17:46:58.668486
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '0004'
down_revision: str | None = '0003'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('search_templates',
    sa.Column('id', sa.UUID(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('user_id', sa.UUID(), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('criteria', postgresql.JSONB(astext_type=sa.Text()), server_default='{}', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('user_id', 'name')
    )
    op.create_index(op.f('ix_search_templates_user_id'), 'search_templates', ['user_id'], unique=False)
    op.add_column('listing_matches', sa.Column('score_details', postgresql.JSONB(astext_type=sa.Text()), server_default='{}', nullable=False))
    op.add_column('notifications', sa.Column('telegram_status', sa.String(length=20), nullable=True))
    op.add_column('notifications', sa.Column('telegram_attempts', sa.Integer(), server_default='0', nullable=False))
    op.create_index('ix_notifications_telegram_pending', 'notifications', ['created_at'], unique=False, postgresql_where=sa.text("telegram_status = 'pending'"))
    op.add_column('users', sa.Column('telegram_chat_id', sa.String(length=64), nullable=True))
    op.add_column('users', sa.Column('telegram_enabled', sa.Boolean(), server_default=sa.text('false'), nullable=False))


def downgrade() -> None:
    op.drop_column('users', 'telegram_enabled')
    op.drop_column('users', 'telegram_chat_id')
    op.drop_index('ix_notifications_telegram_pending', table_name='notifications', postgresql_where=sa.text("telegram_status = 'pending'"))
    op.drop_column('notifications', 'telegram_attempts')
    op.drop_column('notifications', 'telegram_status')
    op.drop_column('listing_matches', 'score_details')
    op.drop_index(op.f('ix_search_templates_user_id'), table_name='search_templates')
    op.drop_table('search_templates')
