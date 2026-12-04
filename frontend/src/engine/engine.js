/**
 * Embrace companion engine (offline / on-device demo mode).
 *
 * Pipeline (mirrors the planned server-side GenAI pipeline):
 *   child input (emotion card, picture choice, text, optional voice)
 *     -> 1. safety layer      (detectSafety: runs FIRST, can override everything)
 *     -> 2. retrieval (RAG)   (retrieve: curated knowledge base, keyword + tag scoring)
 *     -> 3. generation        (compose: short, validated, age-appropriate templates
 *                              grounded in the retrieved entries; in server mode an
 *                              LLM generates text from the same retrieved context)
 *     -> 4. output guard      (length cap, no diagnosis words, trusted-adult reminder)
 *
 * No child data is stored. Nothing leaves the browser in offline mode.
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

// ---------- 2. retrieval ----------
export function retrieve(kb, { emotion, text = '' }, k = 2) {
  const t = normalize(text);
  const scored = kb.entries.map((e) => {
    let score = 0;
    if (emotion && e.tags.includes(emotion)) score += 2;
    for (const kw of e.keywords) if (t && t.includes(normalize(kw))) score += 3;
    return { e, score };
  });
  return scored
    .filter((s) => s.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, k)
    .map((s) => s.e);
}

// ---------- 3. generation (template, grounded) ----------
const VALIDATE = {
  en: {
    happy: 'I can see you feel happy. That is great to share!',
    calm: 'You feel calm. That is a nice, peaceful feeling.',
    sad: 'You feel sad. Thank you for telling me. Sad feelings are okay.',
    angry: 'You feel angry. That is a big feeling, and it is okay to feel it.',
    worried: 'You feel worried. I am here with you.',
    scared: 'You feel scared. You did a good thing by telling me.',
    overwhelmed: 'Everything feels like too much right now. Let us make it smaller together.',
    lonely: 'You feel lonely. You matter, and I am glad you told me.',
    confused: 'You are not sure how you feel. That is okay too.',
    _: 'Thank you for telling me how you feel.',
  },
  ar: {
    happy: 'أرى أنك سعيد. جميل أنك تشاركني!',
    calm: 'أنت تشعر بالهدوء. هذا شعور لطيف ومريح.',
    sad: 'أنت حزين. شكرًا لأنك أخبرتني. لا بأس أن تشعر بالحزن.',
    angry: 'أنت غاضب. هذا شعور كبير، ولا بأس أن تشعر به.',
    worried: 'أنت قلق. أنا هنا معك.',
    scared: 'أنت خائف. أحسنت لأنك أخبرتني.',
    overwhelmed: 'كل شيء يبدو كثيرًا الآن. لنجعله أصغر معًا.',
    lonely: 'أنت تشعر بالوحدة. أنت مهم، وأنا سعيد لأنك أخبرتني.',
    confused: 'لست متأكدًا مما تشعر به. وهذا أيضًا لا بأس به.',
    _: 'شكرًا لأنك أخبرتني بما تشعر.',
  },
};

const FOLLOW_UP = {
  en: { calm: 'Would you like to breathe with me?', talk: 'Do you want to tell me more?', help: 'Who is a grown-up you trust nearby?', story: 'Shall we practice with a short story?' },
  ar: { calm: 'هل تريد أن تتنفس معي؟', talk: 'هل تريد أن تخبرني المزيد؟', help: 'من هو الشخص الكبير الذي تثق به وهو قريب منك؟', story: 'هل نتدرب بقصة قصيرة؟' },
};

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

// ---------- 4. output guard ----------
const BANNED = ['diagnos', 'disorder', 'therapy will', 'cure', 'تشخيص', 'علاج'];
export function guard(text, maxWords = 60) {
  let out = String(text);
  for (const b of BANNED) if (out.toLowerCase().includes(b)) out = out.replace(new RegExp(b, 'gi'), '…');
  const words = out.split(/\s+/);
  return words.length > maxWords ? words.slice(0, maxWords).join(' ') + '…' : out;
}

/**
 * Main response function.
 * @param kb knowledge base JSON
 * @param {{emotion?:string, text?:string, chips?:string[], lang?:'en'|'ar'}} input
 */
export function respond(kb, { emotion, text = '', chips = [], lang = 'en' }) {
  const L = lang === 'ar' ? 'ar' : 'en';
  const safety = detectSafety(text, chips);
  const query = [text, ...chips].join(' ');
  const hits = retrieve(kb, { emotion, text: query });

  if (safety.level !== 'none') {
    const kbHelp = kb.entries.find((e) => e.id === 'kb-trusted-adult');
    return {
      mode: 'offline',
      safety,
      message: SAFETY_MSG[L][safety.level],
      adultCard: SAFETY_MSG[L].adultCard,
      suggestions: ['help', 'calm'],
      sources: kbHelp ? [kbHelp.id] : [],
    };
  }

  const validate = VALIDATE[L][emotion] || VALIDATE[L]._;
  const tip = hits[0]?.tip[L] || '';
  const action = hits[0]?.action || (emotion === 'overwhelmed' ? 'calm' : 'talk');
  const kind = action.startsWith('story') ? 'story' : action;
  const follow = FOLLOW_UP[L][kind] || FOLLOW_UP[L].talk;
  const suggestions = Array.from(new Set([kind, 'calm', 'story', 'talk'])).slice(0, 3);

  return {
    mode: 'offline',
    safety,
    message: guard([validate, tip, follow].filter(Boolean).join(' ')),
    suggestions,
    storyHint: action.startsWith('story:') ? action.split(':')[1] : null,
    sources: hits.map((h) => h.id),
  };
}

// ---------- social story generator ----------
const STORIES = {
  'join-game': {
    en: {
      title: 'Joining a game at break time',
      pages: [
        'At break time, {name} sees some children playing a ball game.',
        '{name} feels {feeling}. Many children feel this way before joining a game.',
        '{name} can take one slow breath first. {strategy}',
        '{name} can walk closer and say: "Can I play too?"',
        'If they say yes, {name} can join and follow the game rules.',
        'If they say no, that is okay. {name} can play something else or ask a teacher for ideas.',
      ],
      practice: {
        q: 'What could {name} say to join the game?',
        options: [
          { text: '"Can I play too?"', good: true, fb: 'Yes! That is a clear and friendly way to ask.' },
          { text: 'Grab the ball', good: false, fb: 'Grabbing can upset others. Asking with words works better.' },
          { text: 'Wait and say nothing', good: false, fb: 'Waiting is okay, but they may not know you want to play. You can ask!' },
        ],
      },
    },
    ar: {
      title: 'المشاركة في اللعب وقت الاستراحة',
      pages: [
        'في وقت الاستراحة، يرى {name} بعض الأطفال يلعبون بالكرة.',
        '{name} يشعر بـ{feeling}. كثير من الأطفال يشعرون هكذا قبل المشاركة في اللعب.',
        'يمكن لـ{name} أن يأخذ نفسًا بطيئًا أولًا. {strategy}',
        'يمكن لـ{name} أن يقترب ويقول: "هل يمكنني اللعب معكم؟"',
        'إذا قالوا نعم، يمكن لـ{name} أن يشارك ويتبع قواعد اللعبة.',
        'إذا قالوا لا، فلا بأس. يمكن لـ{name} أن يلعب شيئًا آخر أو يسأل المعلم عن فكرة.',
      ],
      practice: {
        q: 'ماذا يمكن أن يقول {name} ليشارك في اللعب؟',
        options: [
          { text: '"هل يمكنني اللعب معكم؟"', good: true, fb: 'أحسنت! هذه طريقة واضحة ولطيفة للسؤال.' },
          { text: 'يأخذ الكرة بسرعة', good: false, fb: 'أخذ الكرة قد يزعج الآخرين. السؤال بالكلمات أفضل.' },
          { text: 'ينتظر ولا يقول شيئًا', good: false, fb: 'الانتظار لا بأس به، لكنهم قد لا يعرفون أنك تريد اللعب. يمكنك أن تسأل!' },
        ],
      },
    },
  },
  'loud-lunch': {
    en: {
      title: 'When the lunch room is too loud',
      pages: [
        'The lunch room can be very loud. Many people talk at the same time.',
        'When it is loud, {name} may feel {feeling}. That is okay.',
        '{name} can use a calm plan. {strategy}',
        '{name} can tell a teacher: "It is too loud for me. Can I have a break?"',
        'After a short break, {name} can come back or eat in a quieter place if an adult says it is okay.',
      ],
      practice: {
        q: 'The room is too loud. What can {name} do?',
        options: [
          { text: 'Ask a teacher for a quiet break', good: true, fb: 'Great choice. Asking for a break is a strong thing to do.' },
          { text: 'Run out without telling anyone', good: false, fb: 'Adults need to know where you are so you stay safe. Tell a teacher first.' },
          { text: 'Cover ears and breathe slowly', good: true, fb: 'Yes! That can make the noise feel smaller.' },
        ],
      },
    },
    ar: {
      title: 'عندما يكون مكان الغداء مزعجًا',
      pages: [
        'قد يكون مكان الغداء مزعجًا جدًا. كثير من الناس يتكلمون في نفس الوقت.',
        'عندما يكون المكان مزعجًا، قد يشعر {name} بـ{feeling}. لا بأس بذلك.',
        'يمكن لـ{name} أن يستخدم خطة الهدوء. {strategy}',
        'يمكن لـ{name} أن يقول للمعلم: "المكان مزعج جدًا بالنسبة لي. هل يمكنني أن آخذ استراحة؟"',
        'بعد استراحة قصيرة، يمكن لـ{name} أن يعود أو يأكل في مكان أهدأ إذا وافق شخص كبير.',
      ],
      practice: {
        q: 'المكان مزعج جدًا. ماذا يمكن أن يفعل {name}؟',
        options: [
          { text: 'يطلب من المعلم استراحة هادئة', good: true, fb: 'اختيار رائع. طلب الاستراحة تصرف قوي.' },
          { text: 'يخرج مسرعًا دون أن يخبر أحدًا', good: false, fb: 'يجب أن يعرف الكبار أين أنت لتبقى بأمان. أخبر المعلم أولًا.' },
          { text: 'يغطي أذنيه ويتنفس ببطء', good: true, fb: 'نعم! هذا قد يجعل الضجيج يبدو أصغر.' },
        ],
      },
    },
  },
  'plans-change': {
    en: {
      title: 'When plans change',
      pages: [
        'Sometimes plans change. A trip or a lesson might move to another day.',
        'When plans change, {name} may feel {feeling}. That is a normal feeling.',
        '{name} can ask: "What will happen now?" Knowing the new plan can help.',
        '{name} can use a calm plan. {strategy}',
        'The new plan may be different, and {name} can handle it one step at a time.',
      ],
      practice: {
        q: 'The plan changed. What can {name} ask?',
        options: [
          { text: '"What will happen now?"', good: true, fb: 'Yes! Asking about the new plan helps you feel ready.' },
          { text: 'Shout that it is not fair', good: false, fb: 'It is okay to feel upset. Using calm words helps adults understand you.' },
          { text: '"Can you show me the new plan?"', good: true, fb: 'Great idea. Seeing the plan can make it easier.' },
        ],
      },
    },
    ar: {
      title: 'عندما تتغير الخطط',
      pages: [
        'أحيانًا تتغير الخطط. قد تنتقل رحلة أو حصة إلى يوم آخر.',
        'عندما تتغير الخطط، قد يشعر {name} بـ{feeling}. هذا شعور طبيعي.',
        'يمكن لـ{name} أن يسأل: "ماذا سيحدث الآن؟" معرفة الخطة الجديدة تساعد.',
        'يمكن لـ{name} أن يستخدم خطة الهدوء. {strategy}',
        'قد تكون الخطة الجديدة مختلفة، ويستطيع {name} أن يتعامل معها خطوة بخطوة.',
      ],
      practice: {
        q: 'تغيرت الخطة. ماذا يمكن أن يسأل {name}؟',
        options: [
          { text: '"ماذا سيحدث الآن؟"', good: true, fb: 'نعم! السؤال عن الخطة الجديدة يساعدك على الاستعداد.' },
          { text: 'يصرخ أن هذا ليس عدلًا', good: false, fb: 'لا بأس أن تنزعج. استخدام كلمات هادئة يساعد الكبار على فهمك.' },
          { text: '"هل يمكنك أن تريني الخطة الجديدة؟"', good: true, fb: 'فكرة رائعة. رؤية الخطة تجعل الأمر أسهل.' },
        ],
      },
    },
  },
};

const STRATEGY = {
  en: {
    breathing: 'Breathing in for 4 and out for 4 helps.',
    headphones: 'Putting on headphones can make sounds softer.',
    'quiet-corner': 'Going to a quiet corner for a minute can help.',
    squeeze: 'Squeezing hands tight, then letting go, can help.',
  },
  ar: {
    breathing: 'التنفس للداخل حتى ٤ وللخارج حتى ٤ يساعد.',
    headphones: 'وضع سماعات الأذن يجعل الأصوات أهدأ.',
    'quiet-corner': 'الذهاب إلى زاوية هادئة لدقيقة يمكن أن يساعد.',
    squeeze: 'الضغط على اليدين بقوة ثم إرخاؤهما يمكن أن يساعد.',
  },
};

export const STORY_IDS = Object.keys(STORIES);

/**
 * Personalised social story (offline template generation).
 * In server mode the same slots are filled by an LLM, then passed through guard().
 */
export function generateStory({ scenario = 'join-game', name, feelingLabel, strategy = 'breathing', lang = 'en' }) {
  const L = lang === 'ar' ? 'ar' : 'en';
  const s = (STORIES[scenario] || STORIES['join-game'])[L];
  const who = (name && name.trim()) || (L === 'ar' ? 'سامي' : 'Sam');
  const feeling = feelingLabel || (L === 'ar' ? 'التوتر' : 'nervous');
  const fill = (x) =>
    x.replaceAll('{name}', who).replaceAll('{feeling}', feeling).replaceAll('{strategy}', STRATEGY[L][strategy] || STRATEGY[L].breathing);
  return {
    mode: 'offline',
    scenario,
    title: fill(s.title),
    pages: s.pages.map(fill),
    practice: { q: fill(s.practice.q), options: s.practice.options.map((o) => ({ ...o, text: fill(o.text) })) },
  };
}
