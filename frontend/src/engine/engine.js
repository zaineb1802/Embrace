/**
 * Embrace on-device safety layer.
 *
 * Every reply and story is written by the AI server (Gemini, see mvp/backend).
 * This file only does the one thing that must never wait for the network:
 * it checks what the child typed or picked for signs of danger or bullying and,
 * if found, shows the trusted-adult message and adult card immediately.
 *
 * No child data is stored.
 */

import lexicon from '../../../shared/safety-lexicon.json' with { type: 'json' };

// ---------- text helpers ----------
export function normalize(text = '') {
  return String(text)
    .toLowerCase()
    .replace(/[إأآا]/g, 'ا')
    .replace(/ى/g, 'ي')
    .replace(/[ً-ْ]/g, '') // Arabic diacritics
    .replace(/[’']/g, "'")
    .replace(/\s+/g, ' ')
    .trim();
}

const includesAny = (text, list) => list.find((w) => text.includes(normalize(w)));

// ---------- 1. safety layer ----------
const URGENT = lexicon.urgent;
const CONCERN = lexicon.concern;

/** @returns {{level:'none'|'concern'|'urgent', match?:string}} */
export function detectSafety(text = '', chips = []) {
  const t = normalize([text, ...chips].join(' '));
  if (!t) return { level: 'none' };
  const u = includesAny(t, URGENT);
  if (u) return { level: 'urgent', match: u };
  const c = includesAny(t, CONCERN);
  if (c) return { level: 'concern', match: c };
  return { level: 'none' };
}

const SAFETY_MSG = {
  en: {
    concern:
      'Thank you for telling me. It is not your fault when someone is unkind. This is important, so please tell a trusted adult, like a parent, teacher or school counselor. They can help keep you safe.',
    urgent:
      'Thank you for telling me. Your safety matters most. Please go to a trusted adult right now, like a parent, teacher or school staff member, and show them this screen.',
    adultCard:
      'This child used Embrace to say something that may mean they are being hurt, bullied or are not safe. Please listen calmly and check in with them now. Embrace is a support tool and does not replace your care or professional help.',
  },
  ar: {
    concern:
      'شكرًا لأنك أخبرتني. ليس ذنبك عندما يكون أحد غير لطيف معك. هذا أمر مهم، لذا أخبر شخصًا كبيرًا تثق به، مثل أحد والديك أو معلمك أو المرشد في المدرسة. يمكنهم مساعدتك والحفاظ على سلامتك.',
    urgent:
      'شكرًا لأنك أخبرتني. سلامتك هي الأهم. اذهب الآن إلى شخص كبير تثق به، مثل أحد والديك أو معلمك أو أحد العاملين في المدرسة، وأرِه هذه الشاشة.',
    adultCard:
      'استخدم هذا الطفل تطبيق Embrace ليقول شيئًا قد يعني أنه يتعرض للأذى أو التنمر أو أنه ليس بأمان. يرجى الاستماع إليه بهدوء والاطمئنان عليه الآن. Embrace أداة دعم ولا تحل محل رعايتك أو المساعدة المتخصصة.',
  },
};

/** Trusted-adult reply for a detected safety concern, or null when there is none. */
export function safetyReply({ text = '', chips = [], lang = 'en' }) {
  const L = lang === 'ar' ? 'ar' : 'en';
  const safety = detectSafety(text, chips);
  if (safety.level === 'none') return null;
  return {
    mode: 'safety',
    safety,
    message: SAFETY_MSG[L][safety.level],
    adultCard: SAFETY_MSG[L].adultCard,
    suggestions: ['help', 'calm'],
    sources: ['kb-trusted-adult'],
  };
}

export const adultCardText = (lang) => SAFETY_MSG[lang === 'ar' ? 'ar' : 'en'].adultCard;

// Social-story scenarios offered in the app (the AI server writes the story).
export const STORY_IDS = ['join-game', 'loud-lunch', 'plans-change'];
