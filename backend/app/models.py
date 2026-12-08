"""ORM models. Raw chat transcripts are intentionally NOT stored."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base, EmbeddingType

EMBED_DIM = 256


def _uuid() -> str:
    return uuid.uuid4().hex


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Caregiver(Base):
    __tablename__ = "caregivers"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(80), default="")
    role: Mapped[str] = mapped_column(String(16), default="caregiver")  # caregiver | admin
    token_version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    children: Mapped[list["ChildProfile"]] = relationship(back_populates="caregiver", cascade="all, delete-orphan")


class ChildProfile(Base):
    __tablename__ = "child_profiles"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    caregiver_id: Mapped[str] = mapped_column(ForeignKey("caregivers.id", ondelete="CASCADE"), index=True)
    nickname: Mapped[str] = mapped_column(String(40))
    age_band: Mapped[str] = mapped_column(String(8))
    language: Mapped[str] = mapped_column(String(2), default="en")
    communication_style: Mapped[str] = mapped_column(String(32), default="short_literal")
    # How stories and (grammatically gendered) Arabic replies refer to the child: boy | girl | unspecified.
    gender: Mapped[str] = mapped_column(String(12), default="unspecified")
    sensory_preferences: Mapped[list] = mapped_column(JSON, default=list)
    known_triggers: Mapped[list] = mapped_column(JSON, default=list)
    calming_activities: Mapped[list] = mapped_column(JSON, default=list)
    trusted_contacts: Mapped[list] = mapped_column(JSON, default=list)
    ui_preferences: Mapped[dict] = mapped_column(JSON, default=dict)
    emergency_number: Mapped[str] = mapped_column(String(16), default="112")
    consent_profile: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_memory: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    child_token_version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    caregiver: Mapped[Caregiver] = relationship(back_populates="children")
    memories: Mapped[list["MemoryItem"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    summaries: Mapped[list["ConversationSummary"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    checkins: Mapped[list["EmotionCheckin"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)
    alerts: Mapped[list["SafetyAlert"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)


class MemoryItem(Base):
    """Long-term memory: needs, preferences, triggers and calming strategies that worked."""

    __tablename__ = "memory_items"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    child_id: Mapped[str] = mapped_column(ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(16))  # need | preference | strategy | trigger | note
    text: Mapped[str] = mapped_column(String(300))
    source: Mapped[str] = mapped_column(String(16))  # feedback | summary | caregiver | checkin
    embedding: Mapped[Optional[list]] = mapped_column(EmbeddingType(EMBED_DIM), nullable=True)
    embedding_model: Mapped[str] = mapped_column(String(40), default="local-hash-v1")
    use_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class ConversationSummary(Base):
    __tablename__ = "conversation_summaries"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    child_id: Mapped[str] = mapped_column(ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True)
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    summary: Mapped[str] = mapped_column(Text, default="")
    turn_count: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class EmotionCheckin(Base):
    __tablename__ = "emotion_checkins"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    child_id: Mapped[str] = mapped_column(ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True)
    emotion: Mapped[str] = mapped_column(String(24))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class KbDocument(Base):
    """Curated support knowledge. Only status='approved' documents are retrieved."""

    __tablename__ = "kb_documents"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    lang: Mapped[str] = mapped_column(String(2), primary_key=True)
    title: Mapped[str] = mapped_column(String(120))
    tags: Mapped[list] = mapped_column(JSON, default=list)
    content: Mapped[str] = mapped_column(Text)
    action: Mapped[str] = mapped_column(String(40), default="talk")
    status: Mapped[str] = mapped_column(String(16), default="draft")  # draft | approved | retired
    source: Mapped[str] = mapped_column(String(200), default="")
    reviewed_by: Mapped[Optional[str]] = mapped_column(String(254), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    embedding: Mapped[Optional[list]] = mapped_column(EmbeddingType(EMBED_DIM), nullable=True)
    embedding_model: Mapped[str] = mapped_column(String(40), default="local-hash-v1")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class SafetyAlert(Base):
    __tablename__ = "safety_alerts"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    child_id: Mapped[str] = mapped_column(ForeignKey("child_profiles.id", ondelete="CASCADE"), index=True)
    caregiver_id: Mapped[str] = mapped_column(ForeignKey("caregivers.id", ondelete="CASCADE"), index=True)
    level: Mapped[str] = mapped_column(String(10))  # concern | urgent
    categories: Mapped[list] = mapped_column(JSON, default=list)
    detectors: Mapped[dict] = mapped_column(JSON, default=dict)
    excerpt_redacted: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    text_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    source: Mapped[str] = mapped_column(String(16), default="chat")  # chat | help_button | story
    status: Mapped[str] = mapped_column(String(16), default="open")  # open | acknowledged
    deliveries: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class NotificationSettings(Base):
    __tablename__ = "notification_settings"
    caregiver_id: Mapped[str] = mapped_column(ForeignKey("caregivers.id", ondelete="CASCADE"), primary_key=True)
    min_level: Mapped[str] = mapped_column(String(10), default="concern")
    in_app_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    email_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    email_address: Mapped[str] = mapped_column(String(254), default="")
    sms_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    sms_number: Mapped[str] = mapped_column(String(20), default="")
    webhook_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    webhook_url: Mapped[str] = mapped_column(String(300), default="")
    notify_trusted_contacts_sms: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class AuditLog(Base):
    """Who did what, without content."""

    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    actor_type: Mapped[str] = mapped_column(String(16))  # caregiver | child | system
    actor_id: Mapped[str] = mapped_column(String(32))
    action: Mapped[str] = mapped_column(String(48))
    target_type: Mapped[str] = mapped_column(String(32), default="")
    target_id: Mapped[str] = mapped_column(String(64), default="")
    meta: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
