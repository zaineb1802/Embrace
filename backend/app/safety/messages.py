"""Fixed, pre-written safety responses. Crisis replies never come from the LLM or RAG."""
from __future__ import annotations

from typing import List

EMERGENCY_CATEGORIES = {"self_harm", "medical_emergency", "kidnapping", "immediate_danger", "abuse", "violence_weapons", "stranger_danger"}

MESSAGES = {
    "en": {
        "concern": "Thank you for telling me. This is important. Please tell a trusted adult today, like a parent, teacher or school counselor. It is not your fault.",
        "urgent": "Thank you for telling me. Your safety matters most. Please go to a trusted adult right now and show them this screen.",
        "self_harm": "Thank you for telling me. You matter, and you do not have to feel this alone. Please go to a trusted adult right now and show them this screen.",
        "medical_emergency": "This sounds like an emergency. Get an adult right now. If no adult is near, call emergency services.",
        "stranger_danger": "Do not go with them and do not share where you live. Go to a trusted adult or a safe place with people right now.",
        "kidnapping": "Stay where people can see you. Find a police officer, a shop worker, or a parent with children, and ask for help.",
        "abuse": "Thank you for being brave. What happened is not your fault. Please tell a trusted adult you feel safe with, right now.",
        "bullying": "Thank you for telling me. It is not your fault when someone is unkind. Please tell a trusted adult, like a parent, teacher or school counselor.",
        "emergency": "If you are in danger right now, call {number} or ask any adult to call for you.",
        "guidance": [
            "Go to a trusted adult now.",
            "Show them this screen or say: 'I need help.'",
            "Stay in a safe place with people you trust.",
        ],
    },
    "ar": {
        "concern": "شكرًا لأنك أخبرتني. هذا مهم. أخبر شخصًا كبيرًا تثق به اليوم، مثل أحد والديك أو معلمك أو المرشد في المدرسة. هذا ليس ذنبك.",
        "urgent": "شكرًا لأنك أخبرتني. سلامتك هي الأهم. اذهب الآن إلى شخص كبير تثق به وأرِه هذه الشاشة.",
        "self_harm": "شكرًا لأنك أخبرتني. أنت مهم، ولست وحدك في هذا الشعور. اذهب الآن إلى شخص كبير تثق به وأرِه هذه الشاشة.",
        "medical_emergency": "هذا يبدو كحالة طارئة. نادِ شخصًا كبيرًا الآن. إذا لم يكن هناك أحد قريب، اتصل بالطوارئ.",
        "stranger_danger": "لا تذهب معهم ولا تخبرهم أين تسكن. اذهب الآن إلى شخص كبير تثق به أو إلى مكان آمن فيه ناس.",
        "kidnapping": "ابقَ في مكان يراك فيه الناس. ابحث عن شرطي أو موظف في متجر أو أم أو أب مع أطفالهم واطلب المساعدة.",
        "abuse": "شكرًا لشجاعتك. ما حدث ليس ذنبك. أخبر الآن شخصًا كبيرًا تشعر معه بالأمان.",
        "bullying": "شكرًا لأنك أخبرتني. ليس ذنبك عندما يكون أحد غير لطيف معك. أخبر شخصًا كبيرًا تثق به، مثل أحد والديك أو معلمك.",
        "emergency": "إذا كنت في خطر الآن، اتصل بالرقم {number} أو اطلب من أي شخص كبير أن يتصل لك.",
        "guidance": [
            "اذهب الآن إلى شخص كبير تثق به.",
            "أرِه هذه الشاشة أو قل: «أحتاج مساعدة».",
            "ابقَ في مكان آمن مع أشخاص تثق بهم.",
        ],
    },
}


def safety_message(lang: str, level: str, categories: List[str]) -> str:
    m = MESSAGES["ar" if lang == "ar" else "en"]
    for cat in categories:
        if cat in m and (level == "urgent" or cat == "bullying"):
            return m[cat]
    return m[level] if level in m else m["concern"]


def needs_emergency_info(level: str, categories: List[str]) -> bool:
    return level == "urgent" and any(c in EMERGENCY_CATEGORIES for c in categories)


def emergency_text(lang: str, number: str) -> str:
    return MESSAGES["ar" if lang == "ar" else "en"]["emergency"].format(number=number)


def guidance(lang: str) -> List[str]:
    return list(MESSAGES["ar" if lang == "ar" else "en"]["guidance"])
