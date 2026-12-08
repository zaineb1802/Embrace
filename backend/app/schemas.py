"""Request/response schemas with validation and size limits."""
from __future__ import annotations

import re
from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

Lang = Literal["en", "ar"]
AgeBand = Literal["4-6", "7-9", "10-12", "13-15"]
CommStyle = Literal["short_literal", "visual_supported", "yes_no_choices", "detailed"]
Gender = Literal["boy", "girl", "unspecified"]
Emotion = Literal["happy", "calm", "sad", "angry", "worried", "scared", "overwhelmed", "lonely", "confused"]
SENSORY = {"sound_sensitive", "light_sensitive", "touch_sensitive", "crowd_sensitive", "smell_sensitive",
           "likes_deep_pressure", "likes_movement", "likes_quiet", "likes_music", "prefers_low_stimulation"}
CALMING = {"breathing", "headphones", "quiet_corner", "squeeze", "counting", "music", "drawing", "movement",
           "weighted_blanket", "favourite_topic", "fidget", "hug_trusted_adult"}

_SHORT = r"^[^<>{}\[\]`]*$"  # no markup/delimiter characters in short free-text fields
_PHONE = re.compile(r"^\+?[0-9 ()-]{6,20}$")


def _clean_list(values: List[str], max_items: int, max_len: int) -> List[str]:
    out = []
    for v in values[:max_items]:
        v = re.sub(r"\s+", " ", str(v)).strip()
        if v and not re.search(r"[<>{}\[\]`]", v):
            out.append(v[:max_len])
    return list(dict.fromkeys(out))


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    display_name: str = Field("", max_length=80, pattern=_SHORT)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str


class CaregiverOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    display_name: str
    role: str


class TrustedContact(BaseModel):
    name: str = Field(min_length=1, max_length=40, pattern=_SHORT)
    relation: str = Field("", max_length=30, pattern=_SHORT)
    phone: str = Field("", max_length=20)
    notify: bool = False

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str) -> str:
        v = v.strip()
        if v and not _PHONE.match(v):
            raise ValueError("phone must contain digits, spaces, +, - or brackets only")
        return v


class UiPrefs(BaseModel):
    low_stimulation: bool = False
    reduced_motion: bool = False
    large_text: bool = False
    voice_input: bool = True  # caregiver can turn the chat microphone off


class ChildProfileIn(BaseModel):
    nickname: str = Field(min_length=1, max_length=40, pattern=_SHORT)
    age_band: AgeBand
    language: Lang = "en"
    communication_style: CommStyle = "short_literal"
    gender: Gender = "unspecified"
    sensory_preferences: List[str] = Field(default_factory=list, max_length=20)
    known_triggers: List[str] = Field(default_factory=list, max_length=20)
    calming_activities: List[str] = Field(default_factory=list, max_length=20)
    trusted_contacts: List[TrustedContact] = Field(default_factory=list, max_length=6)
    ui_preferences: UiPrefs = Field(default_factory=UiPrefs)
    emergency_number: str = Field("112", max_length=16, pattern=r"^[0-9+ ]{2,16}$")
    consent_profile: bool
    consent_memory: bool = False

    @field_validator("sensory_preferences", "known_triggers", "calming_activities")
    @classmethod
    def _lists(cls, v: List[str]) -> List[str]:
        return _clean_list(v, 20, 60)

    @field_validator("consent_profile")
    @classmethod
    def _consent(cls, v: bool) -> bool:
        if not v:
            raise ValueError("caregiver consent is required before storing a child profile")
        return v


class ChildProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    nickname: str
    age_band: str
    language: str
    communication_style: str
    gender: str = "unspecified"
    sensory_preferences: List[str]
    known_triggers: List[str]
    calming_activities: List[str]
    trusted_contacts: List[dict]
    ui_preferences: dict
    emergency_number: str
    consent_profile: bool
    consent_memory: bool
    consent_updated_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class ChildSelfOut(BaseModel):
    """What a child session may see about itself (no triggers or caregiver notes)."""
    id: str
    nickname: str
    age_band: str
    language: str
    communication_style: str
    gender: str = "unspecified"
    calming_activities: List[str]
    trusted_contacts: List[dict]
    ui_preferences: dict
    emergency_number: str


class ContactsIn(BaseModel):
    trusted_contacts: List[TrustedContact] = Field(max_length=6)


class ConsentIn(BaseModel):
    consent_memory: bool


class ChildTokenOut(BaseModel):
    child_token: str
    child_id: str
    expires_in_days: int


class Turn(BaseModel):
    role: Literal["child", "buddy"]
    text: str = Field(max_length=600)


class ChatIn(BaseModel):
    session_id: str = Field(min_length=2, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    text: str = Field("", max_length=500)
    emotion: Optional[Emotion] = None
    lang: Optional[Lang] = None
    recent: List[Turn] = Field(default_factory=list, max_length=10)


class SafetyInfo(BaseModel):
    level: str
    categories: List[str] = []


class SafetyGuidance(BaseModel):
    steps: List[str]
    trusted_adults: List[dict]
    emergency: bool
    emergency_text: Optional[str] = None
    emergency_number: Optional[str] = None


class ChatOut(BaseModel):
    mode: Literal["ai", "fallback", "safety"]
    message: str
    suggestions: List[str]
    safety: SafetyInfo
    guidance: Optional[SafetyGuidance] = None
    alert_id: Optional[str] = None
    sources: List[str] = []
    memory_used: int = 0
    provider: Optional[str] = None


class StoryIn(BaseModel):
    scenario: Literal["join-game", "loud-lunch", "plans-change", "new-place", "waiting-turn"] = "join-game"
    emotion: Optional[Emotion] = None
    strategy: Optional[str] = Field(None, max_length=40, pattern=_SHORT)
    lang: Optional[Lang] = None


class StoryOption(BaseModel):
    text: str
    good: bool
    fb: str


class StoryOut(BaseModel):
    mode: Literal["ai", "fallback"]
    title: str
    pages: List[str]
    practice_q: str
    options: List[StoryOption]


class CheckinIn(BaseModel):
    emotion: Emotion


class FeedbackIn(BaseModel):
    activity: str = Field(min_length=2, max_length=40, pattern=r"^[a-z_:-]+$")
    helped: bool
    emotion: Optional[Emotion] = None


class HelpIn(BaseModel):
    lang: Optional[Lang] = None


class MemoryItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    kind: str
    text: str
    source: str
    use_count: int
    created_at: datetime


class MemoryItemIn(BaseModel):
    kind: Literal["need", "preference", "strategy", "trigger", "note"]
    text: str = Field(min_length=2, max_length=200, pattern=_SHORT)


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    child_id: str
    level: str
    categories: List[str]
    excerpt_redacted: Optional[str]
    source: str
    status: str
    deliveries: List[dict]
    created_at: datetime
    acknowledged_at: Optional[datetime]
    child_nickname: Optional[str] = None


class NotificationSettingsIO(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    min_level: Literal["concern", "urgent"] = "concern"
    in_app_enabled: bool = True
    email_enabled: bool = False
    email_address: str = Field("", max_length=254)
    sms_enabled: bool = False
    sms_number: str = Field("", max_length=20)
    webhook_enabled: bool = False
    webhook_url: str = Field("", max_length=300)
    notify_trusted_contacts_sms: bool = False

    @field_validator("email_address")
    @classmethod
    def _email(cls, v: str) -> str:
        if v and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", v):
            raise ValueError("invalid email address")
        return v

    @field_validator("sms_number")
    @classmethod
    def _sms(cls, v: str) -> str:
        if v and not _PHONE.match(v):
            raise ValueError("invalid phone number")
        return v

    @field_validator("webhook_url")
    @classmethod
    def _hook(cls, v: str) -> str:
        if v and not v.startswith("https://"):
            raise ValueError("webhook URL must use https://")
        return v


class ProviderStatus(BaseModel):
    in_app: bool = True
    email: bool
    sms: bool
    webhook: bool = True
    push_note: str = "Mobile push is delivered by polling the caregiver dashboard; use the webhook (e.g. ntfy) for phone push."


class KbDocOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    lang: str
    title: str
    content: str
    tags: List[str]
    action: str
    status: str
    source: str
    reviewed_by: Optional[str]
    reviewed_at: Optional[datetime]


class KbReviewIn(BaseModel):
    lang: Lang
    status: Literal["approved", "draft", "retired"]
