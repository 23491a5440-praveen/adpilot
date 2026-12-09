"""add_users_auth_and_campaign_ownership

Revision ID: 95fded20c7c8
Revises: 204c82568a19
Create Date: 2026-12-02 22:34:53.251118

"""
from typing import Sequence, Union
import secrets

from alembic import context, op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '95fded20c7c8'
down_revision: Union[str, Sequence[str], None] = '204c82568a19'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create users & revoked_tokens tables and enforce campaign user_id ownership."""
    op.create_table(
        'revoked_tokens',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('jti', sa.String(length=64), nullable=False),
        sa.Column('expires_at', sa.DateTime(), nullable=False),
        sa.Column('revoked_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_revoked_tokens_expires_at'), 'revoked_tokens', ['expires_at'], unique=False)
    op.create_index(op.f('ix_revoked_tokens_jti'), 'revoked_tokens', ['jti'], unique=True)

    op.create_table(
        'users',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('full_name', sa.String(length=120), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('hashed_password', sa.String(length=255), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_users_email'), 'users', ['email'], unique=True)

    # Step 1: Add nullable user_id first so pre-existing seeded campaigns can be backfilled safely.
    op.add_column('campaigns', sa.Column('user_id', sa.Integer(), nullable=True))

    if not context.is_offline_mode():
        bind = op.get_bind()
        orphan_count = bind.execute(
            sa.text("SELECT COUNT(1) FROM campaigns WHERE user_id IS NULL")
        ).scalar()
        if orphan_count and orphan_count > 0:
            demo_user_id = bind.execute(
                sa.text("SELECT id FROM users WHERE email = :email"),
                {"email": "demo@adpilot.local"},
            ).scalar()
            if demo_user_id is None:
                from pwdlib import PasswordHash

                temp_hash = PasswordHash.recommended().hash(secrets.token_urlsafe(32))
                bind.execute(
                    sa.text(
                        "INSERT INTO users (full_name, email, hashed_password, is_active) "
                        "VALUES (:full_name, :email, :hashed_password, :is_active)"
                    ),
                    {
                        "full_name": "AdPilot Demo Workspace",
                        "email": "demo@adpilot.local",
                        "hashed_password": temp_hash,
                        "is_active": True,
                    },
                )
                demo_user_id = bind.execute(
                    sa.text("SELECT id FROM users WHERE email = :email"),
                    {"email": "demo@adpilot.local"},
                ).scalar()
            bind.execute(
                sa.text("UPDATE campaigns SET user_id = :uid WHERE user_id IS NULL"),
                {"uid": demo_user_id},
            )

    # Step 2: Enforce NOT NULL, FK constraint, and indexes (batch mode supports SQLite & MSSQL).
    with op.batch_alter_table('campaigns') as batch_op:
        batch_op.alter_column('user_id', existing_type=sa.Integer(), nullable=False)
        batch_op.create_index(op.f('ix_campaigns_user_id'), ['user_id'], unique=False)
        batch_op.create_index('ix_campaigns_user_status', ['user_id', 'status'], unique=False)
        batch_op.create_foreign_key(
            'fk_campaigns_user_id',
            'users',
            ['user_id'],
            ['id'],
            ondelete='CASCADE',
        )


def downgrade() -> None:
    """Remove campaign ownership, users table, and revoked_tokens table."""
    with op.batch_alter_table('campaigns') as batch_op:
        batch_op.drop_constraint('fk_campaigns_user_id', type_='foreignkey')
        batch_op.drop_index('ix_campaigns_user_status')
        batch_op.drop_index(op.f('ix_campaigns_user_id'))
        batch_op.drop_column('user_id')

    op.drop_index(op.f('ix_users_email'), table_name='users')
    op.drop_table('users')
    op.drop_index(op.f('ix_revoked_tokens_jti'), table_name='revoked_tokens')
    op.drop_index(op.f('ix_revoked_tokens_expires_at'), table_name='revoked_tokens')
    op.drop_table('revoked_tokens')
