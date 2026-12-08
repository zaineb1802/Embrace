"""Child-session endpoints (device token issued by a caregiver)."""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from sqlalchemy.orm import Session

from ..db import get_db
from ..memory import service as memory
from ..models import ChildProfile, EmotionCheckin
from ..safety.pipeline import SafetyAssessment
from ..schemas import ChatIn, ChatOut, CheckinIn, ChildSelfOut, FeedbackIn, HelpIn, StoryIn, StoryOut
from ..security import require_child
from ..services.chat import handle_chat, safety_response, update_memory_job
from ..services.llm import LLMClient
from ..services.story import make_story

router = APIRouter(prefix="/v1", tags=["child"])

ACTIVITY_TEXT = {
    "calm:breathing": "Slow breathing in calm mode", "calm:quiet": "Quiet activities in calm mode",
    "calm:blue_things": "Finding 5 blue things (looking around)", "calm:squeeze_hands": "Squeezing then relaxing hands",
    "calm:hum": "Humming a soft sound", "calm:feet_floor": "Pressing feet into the floor",
    "story": "Practising a social story", "headphones": "Using headphones", "squeeze": "Squeezing hands",
}


def get_llm(request: Request) -> LLMClient:
    return request.app.state.llm


@router.get("/child/me", response_model=ChildSelfOut)
def child_me(child: ChildProfile = Depends(require_child)):
    return ChildSelfOut(id=child.id, nickname=child.nickname, age_band=child.age_band, language=child.language,
                        communication_style=child.communication_style, gender=child.gender or "unspecified",
                        calming_activities=child.calming_activities,
                        trusted_contacts=[{"name": c.get("name"), "relation": c.get("relation"), "phone": c.get("phone", "")}
                                          for c in child.trusted_contacts or []],
                        ui_preferences=child.ui_preferences or {}, emergency_number=child.emergency_number)


@router.post("/chat", response_model=ChatOut)
async def chat(inp: ChatIn, bg: BackgroundTasks, child: ChildProfile = Depends(require_child), db: Session = Depends(get_db),
               llm: LLMClient = Depends(get_llm)):
    resp, job = await handle_chat(db, llm, child, inp)
    if job:
        bg.add_task(update_memory_job, llm, job)
    return resp


@router.post("/story", response_model=StoryOut)
async def story(inp: StoryIn, child: ChildProfile = Depends(require_child), db: Session = Depends(get_db),
                llm: LLMClient = Depends(get_llm)):
    return await make_story(db, llm, child, inp)


@router.post("/child/checkin", status_code=201)
def checkin(inp: CheckinIn, child: ChildProfile = Depends(require_child), db: Session = Depends(get_db)):
    stored = False
    if child.consent_memory:
        db.add(EmotionCheckin(child_id=child.id, emotion=inp.emotion))
        db.commit()
        stored = True
    return {"stored": stored}


@router.post("/child/feedback", status_code=201)
def feedback(inp: FeedbackIn, child: ChildProfile = Depends(require_child), db: Session = Depends(get_db)):
    """'This helped' / 'did not help' after a calming activity -> long-term strategy memory."""
    label = ACTIVITY_TEXT.get(inp.activity, inp.activity.replace("_", " ").replace(":", " "))
    when = f" when feeling {inp.emotion}" if inp.emotion else ""
    text = f"{label} helped{when}" if inp.helped else f"{label} did not help{when}"
    item = memory.add_memory(db, child, "strategy" if inp.helped else "note", text, "feedback")
    return {"stored": item is not None}


@router.post("/child/help", response_model=ChatOut)
async def help_button(inp: HelpIn, child: ChildProfile = Depends(require_child), db: Session = Depends(get_db)):
    """The child pressed 'I need help': always alert the caregiver (concern) and show guidance."""
    a = SafetyAssessment(level="concern", categories=["immediate_danger"], detectors={"source": {"help_button": True}})
    return await safety_response(db, child, inp.lang or child.language, a, "", "help_button")
