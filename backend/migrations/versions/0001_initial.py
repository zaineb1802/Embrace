"""initial schema: caregivers, child profiles, memory, KB (pgvector on PostgreSQL), alerts, audit

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-08
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

EMBED_DIM = 256


def _embedding_type():
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        from pgvector.sqlalchemy import Vector

        return Vector(EMBED_DIM)
    return sa.JSON()


def _ts(name, nullable=False, index=False):
    return sa.Column(name, sa.DateTime(timezone=True), nullable=nullable, index=index)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "caregivers",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("email", sa.String(254), nullable=False, unique=True, index=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("display_name", sa.String(80), nullable=False, server_default=""),
        sa.Column("role", sa.String(16), nullable=False, server_default="caregiver"),
        sa.Column("token_version", sa.Integer, nullable=False, server_default="1"),
        _ts("created_at"),
    )
    op.create_table(
        "child_profiles",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("caregiver_id", sa.String(32), sa.ForeignKey("caregivers.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("nickname", sa.String(40), nullable=False),
        sa.Column("age_band", sa.String(8), nullable=False),
        sa.Column("language", sa.String(2), nullable=False, server_default="en"),
        sa.Column("communication_style", sa.String(32), nullable=False, server_default="short_literal"),
        sa.Column("sensory_preferences", sa.JSON, nullable=False),
        sa.Column("known_triggers", sa.JSON, nullable=False),
        sa.Column("calming_activities", sa.JSON, nullable=False),
        sa.Column("trusted_contacts", sa.JSON, nullable=False),
        sa.Column("ui_preferences", sa.JSON, nullable=False),
        sa.Column("emergency_number", sa.String(16), nullable=False, server_default="112"),
        sa.Column("consent_profile", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("consent_memory", sa.Boolean, nullable=False, server_default=sa.false()),
        _ts("consent_updated_at", nullable=True),
        sa.Column("child_token_version", sa.Integer, nullable=False, server_default="1"),
        _ts("created_at"),
        _ts("updated_at"),
    )
    op.create_table(
        "memory_items",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("child_id", sa.String(32), sa.ForeignKey("child_profiles.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("text", sa.String(300), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("embedding", _embedding_type(), nullable=True),
        sa.Column("embedding_model", sa.String(40), nullable=False, server_default="local-hash-v1"),
        sa.Column("use_count", sa.Integer, nullable=False, server_default="0"),
        _ts("created_at"),
        _ts("last_used_at", nullable=True),
    )
    op.create_table(
        "conversation_summaries",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("child_id", sa.String(32), sa.ForeignKey("child_profiles.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("session_id", sa.String(64), nullable=False, index=True),
        sa.Column("summary", sa.Text, nullable=False, server_default=""),
        sa.Column("turn_count", sa.Integer, nullable=False, server_default="0"),
        _ts("updated_at"),
    )
    op.create_table(
        "emotion_checkins",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("child_id", sa.String(32), sa.ForeignKey("child_profiles.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("emotion", sa.String(24), nullable=False),
        _ts("created_at"),
    )
    op.create_table(
        "kb_documents",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("lang", sa.String(2), primary_key=True),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("tags", sa.JSON, nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("action", sa.String(40), nullable=False, server_default="talk"),
        sa.Column("status", sa.String(16), nullable=False, server_default="draft"),
        sa.Column("source", sa.String(200), nullable=False, server_default=""),
        sa.Column("reviewed_by", sa.String(254), nullable=True),
        _ts("reviewed_at", nullable=True),
        sa.Column("embedding", _embedding_type(), nullable=True),
        sa.Column("embedding_model", sa.String(40), nullable=False, server_default="local-hash-v1"),
        _ts("updated_at"),
    )
    op.create_table(
        "safety_alerts",
        sa.Column("id", sa.String(32), primary_key=True),
        sa.Column("child_id", sa.String(32), sa.ForeignKey("child_profiles.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("caregiver_id", sa.String(32), sa.ForeignKey("caregivers.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("level", sa.String(10), nullable=False),
        sa.Column("categories", sa.JSON, nullable=False),
        sa.Column("detectors", sa.JSON, nullable=False),
        sa.Column("excerpt_redacted", sa.String(200), nullable=True),
        sa.Column("text_sha256", sa.String(64), nullable=True),
        sa.Column("source", sa.String(16), nullable=False, server_default="chat"),
        sa.Column("status", sa.String(16), nullable=False, server_default="open"),
        sa.Column("deliveries", sa.JSON, nullable=False),
        _ts("created_at", index=True),
        _ts("acknowledged_at", nullable=True),
    )
    op.create_table(
        "notification_settings",
        sa.Column("caregiver_id", sa.String(32), sa.ForeignKey("caregivers.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("min_level", sa.String(10), nullable=False, server_default="concern"),
        sa.Column("in_app_enabled", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("email_enabled", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("email_address", sa.String(254), nullable=False, server_default=""),
        sa.Column("sms_enabled", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("sms_number", sa.String(20), nullable=False, server_default=""),
        sa.Column("webhook_enabled", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("webhook_url", sa.String(300), nullable=False, server_default=""),
        sa.Column("notify_trusted_contacts_sms", sa.Boolean, nullable=False, server_default=sa.false()),
        _ts("updated_at"),
    )
    op.create_table(
        "audit_log",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("actor_type", sa.String(16), nullable=False),
        sa.Column("actor_id", sa.String(32), nullable=False),
        sa.Column("action", sa.String(48), nullable=False),
        sa.Column("target_type", sa.String(32), nullable=False, server_default=""),
        sa.Column("target_id", sa.String(64), nullable=False, server_default=""),
        sa.Column("meta", sa.JSON, nullable=False),
        _ts("created_at", index=True),
    )
    if bind.dialect.name == "postgresql":
        op.execute("CREATE INDEX IF NOT EXISTS ix_kb_embedding ON kb_documents USING hnsw (embedding vector_cosine_ops)")
        op.execute("CREATE INDEX IF NOT EXISTS ix_memory_embedding ON memory_items USING hnsw (embedding vector_cosine_ops)")


def downgrade() -> None:
    for t in ("audit_log", "notification_settings", "safety_alerts", "kb_documents", "emotion_checkins",
              "conversation_summaries", "memory_items", "child_profiles", "caregivers"):
        op.drop_table(t)
