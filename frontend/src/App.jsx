import { useEffect, useRef, useState, useCallback } from 'react';
import { EMOTIONS, CHIPS, T } from './i18n.js';
import { getResponse, getStory, checkServer } from './engine/api.js';
import { STORY_IDS } from './engine/engine.js';
import Mascot from './components/Mascot.jsx';
import EmotionShape from './components/EmotionShape.jsx';

// ---------- speech helpers (optional, browser-provided; never autoplay) ----------
function speak(text, lang) {
  try {
    if (!('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = lang === 'ar' ? 'ar-SA' : 'en-US';
    u.rate = 0.9;
    const v = window.speechSynthesis.getVoices().find((x) => x.lang?.startsWith(lang === 'ar' ? 'ar' : 'en'));
    if (v) u.voice = v;
    window.speechSynthesis.speak(u);
  } catch {
    /* TTS is optional */
  }
}
const stopSpeech = () => {
  try {
    window.speechSynthesis?.cancel();
  } catch {
    /* ignore */
  }
};
const SpeechRec = typeof window !== 'undefined' && (window.SpeechRecognition || window.webkitSpeechRecognition);

const prefersReducedMotion = () =>
  typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

const haptic = (reduceMotion, ms = 12) => {
  try {
    if (!reduceMotion && typeof navigator !== 'undefined' && navigator.vibrate) {
      navigator.vibrate(ms);
    }
  } catch {
    /* haptics are optional */
  }
};

function playChime(phase) {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.value = phase === 'in' ? 528 : 396;
    gain.gain.setValueAtTime(0.001, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.06, ctx.currentTime + 0.08);
    gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.55);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.6);
    setTimeout(() => ctx.close?.().catch(() => {}), 700);
  } catch {
    /* Web Audio is optional */
  }
}

const DEFAULT_SETTINGS = {
  sound: true,
  autoRead: false,
  reduceMotion: prefersReducedMotion(),
  lowStim: false,
  bigText: false,
};

function loadSaved(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback;
  }
}

// Simple line icons (decorative; every button also has a text label).
const Icon = ({ name }) => {
  const d = {
    home: 'M4 11 L12 4 L20 11 M6 10 V20 H18 V10',
    feel: 'M12 20 C6 16 3 13 3 9 C3 6 5 4 8 4 C10 4 11 5 12 7 C13 5 14 4 16 4 C19 4 21 6 21 9 C21 13 18 16 12 20Z',
    calm: 'M3 12 C6 8 9 8 12 12 C15 16 18 16 21 12 M3 17 C6 13 9 13 12 17 C15 21 18 21 21 17',
    help: 'M8 11 V6 A1.5 1.5 0 0 1 11 6 V10 M11 9 V4.5 A1.5 1.5 0 0 1 14 4.5 V10 M14 8 A1.5 1.5 0 0 1 17 8 V14 C17 18 14 21 11 21 C8 21 6 19 5 16 L4 13 A1.5 1.5 0 0 1 7 12 L8 14',
    gear: 'M12 9 A3 3 0 1 0 12 15 A3 3 0 1 0 12 9Z M10.3 3 H13.7 L14.2 5.4 L16.3 6.6 L18.6 5.8 L20.3 8.7 L18.5 10.3 V13.7 L20.3 15.3 L18.6 18.2 L16.3 17.4 L14.2 18.6 L13.7 21 H10.3 L9.8 18.6 L7.7 17.4 L5.4 18.2 L3.7 15.3 L5.5 13.7 V10.3 L3.7 8.7 L5.4 5.8 L7.7 6.6 L9.8 5.4Z',
    back: 'M15 5 L8 12 L15 19',
    story: 'M4 5 C7 4 10 4 12 6 C14 4 17 4 20 5 V19 C17 18 14 18 12 20 C10 18 7 18 4 19Z M12 6 V20',
    speaker: 'M4 9 H8 L13 5 V19 L8 15 H4Z M16 9 C17.5 10.5 17.5 13.5 16 15 M18.5 6.5 C21.5 9.5 21.5 14.5 18.5 17.5',
    check: 'M5 12 L10 17 L19 7',
    shield: 'M12 3 L19 6 V11 C19 16 16 19 12 21 C8 19 5 16 5 11 V6Z M9 12 L11 14 L15 10',
  }[name];
  return (
    <svg className="icon" viewBox="0 0 24 24" width="24" height="24" aria-hidden="true" focusable="false">
      <path d={d} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
};

export default function App() {
  const [lang, setLang] = useState(() => {
    const saved = loadSaved('embrace-lang-v1', 'en');
    return saved === 'ar' ? 'ar' : 'en';
  });
  const [screen, setScreen] = useState('home');
  const [settings, setSettings] = useState(() => ({
    ...DEFAULT_SETTINGS,
    ...loadSaved('embrace-settings-v1', {}),
  }));
  const [emotion, setEmotion] = useState(null);
  const [chips, setChips] = useState([]);
  const [adultCard, setAdultCard] = useState(null);
  const [storyHint, setStoryHint] = useState(null);
  const t = T[lang];
  const rtl = lang === 'ar';
  const headingRef = useRef(null);

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = rtl ? 'rtl' : 'ltr';
    document.title = rtl ? 'Embrace — رفيقك الهادئ' : 'Embrace — your calm companion';
    try {
      localStorage.setItem('embrace-lang-v1', JSON.stringify(lang));
    } catch {
      /* ignore */
    }
  }, [lang, rtl]);

  useEffect(() => {
    try {
      localStorage.setItem('embrace-settings-v1', JSON.stringify(settings));
    } catch {
      /* ignore */
    }
  }, [settings]);

  // Move focus to the new screen heading for keyboard and screen-reader users.
  useEffect(() => {
    headingRef.current?.focus();
    window.scrollTo?.(0, 0);
  }, [screen]);

  useEffect(() => {
    if (!settings.sound) stopSpeech();
  }, [settings.sound]);

  // Tell the adult running the demo right away if the AI server is not running.
  const [server, setServer] = useState({ ok: true });
  useEffect(() => {
    checkServer().then(setServer);
  }, []);

  const go = useCallback((s) => setScreen(s), []);
  const say = useCallback((text) => settings.sound && speak(text, lang), [lang, settings.sound]);

  const cls = [
    'app',
    settings.lowStim && 'low-stim',
    settings.reduceMotion && 'reduce-motion',
    settings.bigText && 'big-text',
  ]
    .filter(Boolean)
    .join(' ');

  const common = { t, lang, headingRef, say, sound: settings.sound, reduceMotion: settings.reduceMotion };
  const screens = {
    home: <Welcome {...common} go={go} />,
    feelings: (
      <Feelings
        {...common}
        onDone={(e, c) => {
          setEmotion(e);
          setChips(c);
          go('chat');
        }}
      />
    ),
    chat: (
      <Chat
        {...common}
        emotion={emotion}
        chips={chips}
        settings={settings}
        go={go}
        onAdult={(card) => {
          setAdultCard(card);
          go('help');
        }}
        onStoryHint={setStoryHint}
      />
    ),
    calm: <Calm {...common} settings={settings} />,
    story: <Story {...common} emotion={emotion} hint={storyHint} />,
    help: <Help {...common} adultCard={adultCard} />,
    settings: <Settings {...common} settings={settings} setSettings={setSettings} setLang={setLang} />,
  };

  const nav = [
    { id: 'home', icon: 'home', label: t.navHome },
    { id: 'feelings', icon: 'feel', label: t.navFeel },
    { id: 'calm', icon: 'calm', label: t.navCalm },
    { id: 'help', icon: 'help', label: t.navHelp },
  ];
  const activeNav = screen === 'chat' ? 'feelings' : screen;

  return (
    <div className={cls}>
      <div className="bg-clouds" aria-hidden="true">
        <span className="cloud c1" />
        <span className="cloud c2" />
        <span className="cloud c3" />
      </div>
      <a className="skip" href="#main">
        {t.skip}
      </a>
      <header className="topbar">
        {screen === 'home' ? (
          <span className="brand">
            <Mascot pose="happy" size="xs" />
            <span>
              <strong>{t.appName}</strong>
              <small>{t.tagline}</small>
            </span>
          </span>
        ) : (
          <button className="icon-btn back" onClick={() => go('home')}>
            <span className={rtl ? 'flip' : ''}>
              <Icon name="back" />
            </span>
            <span>{t.home}</span>
          </button>
        )}
        <div className="top-actions">
          <button
            className="pill"
            onClick={() => setLang(rtl ? 'en' : 'ar')}
            aria-label={rtl ? 'التبديل إلى الإنجليزية' : 'Switch to Arabic'}
            lang={rtl ? 'en' : 'ar'}
            data-testid="lang-toggle"
          >
            {t.language}
          </button>
          <button
            className="icon-btn square"
            onClick={() => go('settings')}
            aria-label={t.settings}
            aria-current={screen === 'settings' ? 'page' : undefined}
            data-testid="open-settings"
          >
            <Icon name="gear" />
          </button>
        </div>
      </header>

      <main id="main" className={`screen screen-${screen}`}>
        {!server.ok && (
          <p className="notice" role="status" data-testid="server-banner">
            {t.serverBanner}
          </p>
        )}
        {screens[screen]}
      </main>

      {screen !== 'chat' && (
        <nav className="tabbar" aria-label={t.mainNav}>
          {nav.map((n) => (
            <button
              key={n.id}
              className={`tab tab-${n.id} ${activeNav === n.id ? 'on' : ''}`}
              aria-current={activeNav === n.id ? 'page' : undefined}
              onClick={() => go(n.id)}
              data-testid={`nav-${n.id}`}
            >
              <span className="tab-icon" aria-hidden="true">
                <Icon name={n.icon} />
              </span>
              <span className="tab-label">{n.label}</span>
            </button>
          ))}
        </nav>
      )}
    </div>
  );
}

// ---------- 1. Welcome ----------
function Welcome({ t, go, headingRef, say, sound, reduceMotion }) {
  const [promptIdx, setPromptIdx] = useState(-1);
  const [greeted, setGreeted] = useState(false);

  const handleBuddyTap = () => {
    const nextIdx = (promptIdx + 1) % t.mascotPrompts.length;
    setPromptIdx(nextIdx);
    setGreeted(true);
    haptic(reduceMotion, 14);
    if (sound) say(t.mascotPrompts[nextIdx]);
  };

  const tiles = [
    { id: 'calm', icon: 'calm', title: t.calm, sub: t.calmSub, tone: 'blue' },
    { id: 'story', icon: 'story', title: t.story, sub: t.storySub, tone: 'sand' },
    { id: 'help', icon: 'help', title: t.help, sub: t.helpSub, tone: 'coral' },
  ];
  return (
    <section aria-labelledby="h-home" className="welcome">
      <div className="greet">
        <div className="mascot-hero-wrap">
          <Mascot
            pose="hello"
            size="lg"
            alt={t.mascotHello}
            className="greet-mascot"
            floating
            interactive
            interactLabel={t.mascotInteract}
            onInteract={handleBuddyTap}
          />
          <span className="mascot-hint" aria-hidden="true">
            {t.mascotTapHint}
          </span>
        </div>
        <div className={`bubble ${greeted ? 'bubble-pop' : ''}`} key={promptIdx}>
          <h1 id="h-home" ref={headingRef} tabIndex={-1}>
            {t.welcomeTitle}
          </h1>
          <p>{promptIdx >= 0 ? t.mascotPrompts[promptIdx] : t.welcomeBody}</p>
          <div className="bubble-actions">
            <button className="pill bubble-talk" onClick={() => go('chat')} data-testid="talk-to-buddy">
              💬 {t.talkToBuddy}
            </button>
          </div>
        </div>
      </div>
      <button className="hero-action" onClick={() => go('feelings')} data-testid="tile-feelings">
        <span className="hero-shapes" aria-hidden="true">
          <EmotionShape id="happy" color="var(--emo-happy)" size={44} />
          <EmotionShape id="calm" color="var(--emo-calm)" size={44} />
          <EmotionShape id="sad" color="var(--emo-sad)" size={44} />
        </span>
        <span className="tile-title">{t.feel}</span>
        <span className="tile-sub">{t.feelSub}</span>
      </button>
      <div className="routine-strip" aria-label={t.routineTitle}>
        <button className="routine-step" onClick={() => go('feelings')}>
          <span className="routine-badge">1</span>
          <span>{t.routineFirst}</span>
        </button>
        <span className="routine-arrow" aria-hidden="true">→</span>
        <button className="routine-step" onClick={() => go('calm')}>
          <span className="routine-badge">2</span>
          <span>{t.routineThen}</span>
        </button>
      </div>
      <div className="tiles">
        {tiles.map((x) => (
          <button key={x.id} className={`tile ${x.tone}`} onClick={() => go(x.id)} data-testid={`tile-${x.id}`}>
            <span className="tile-icon">
              <Icon name={x.icon} />
            </span>
            <span className="tile-text">
              <span className="tile-title">{x.title}</span>
              <span className="tile-sub">{x.sub}</span>
            </span>
          </button>
        ))}
      </div>
      <p className="fine">{t.disclaimer}</p>
    </section>
  );
}

// ---------- 2. Feelings ----------
function Feelings({ t, lang, onDone, headingRef, reduceMotion }) {
  const [sel, setSel] = useState(null);
  const [chips, setChips] = useState([]);
  const toggle = (id) => {
    haptic(reduceMotion, 10);
    setChips((c) => (c.includes(id) ? c.filter((x) => x !== id) : [...c, id]));
  };
  const buddyPose = sel === 'happy' || sel === 'calm' ? 'happy' : sel ? 'gentle' : 'listen';
  return (
    <section aria-labelledby="h-feel">
      <div className="screen-head">
        <Mascot pose={buddyPose} size="sm" floating />
        <h1 id="h-feel" ref={headingRef} tabIndex={-1}>
          {t.pickFeeling}
        </h1>
      </div>
      <div className="emotions" role="radiogroup" aria-labelledby="h-feel">
        {EMOTIONS.map((e) => (
          <button
            key={e.id}
            role="radio"
            aria-checked={sel === e.id}
            className={`emotion ${sel === e.id ? 'selected' : ''}`}
            onClick={() => {
              haptic(reduceMotion, 14);
              setSel(e.id);
            }}
            data-testid={`emotion-${e.id}`}
          >
            <EmotionShape id={e.id} color={`var(--emo-${e.id})`} size={92} />
            <span className="emo-label">{e[lang]}</span>
            {sel === e.id && (
              <span className="check" aria-hidden="true">
                <Icon name="check" />
              </span>
            )}
          </button>
        ))}
      </div>
      {sel && (
        <>
          <h2>{t.whatHappened}</h2>
          <div className="chips">
            {CHIPS.map((c) => (
              <button
                key={c.id}
                className={`chip ${chips.includes(c.id) ? 'on' : ''}`}
                aria-pressed={chips.includes(c.id)}
                onClick={() => toggle(c.id)}
                data-testid={`chip-${c.id}`}
              >
                <span aria-hidden="true">{c.emoji}</span> {c[lang]}
              </button>
            ))}
          </div>
          <div className="sticky-action">
            <button
              className="primary wide"
              onClick={() =>
                onDone(
                  sel,
                  chips.map((id) => CHIPS.find((c) => c.id === id)[lang])
                )
              }
              data-testid="feel-next"
            >
              {t.next} <span aria-hidden="true">{lang === 'ar' ? '←' : '→'}</span>
            </button>
          </div>
        </>
      )}
    </section>
  );
}

// ---------- 3. Companion chat ----------
function Chat({ t, lang, emotion, chips, settings, say, sound, headingRef, go, onAdult, onStoryHint }) {
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [listening, setListening] = useState(false);
  const started = useRef(false);
  const endRef = useRef(null);
  const emo = EMOTIONS.find((e) => e.id === emotion);

  // The conversation so far is sent with each message so the AI remembers it.
  // It lives only in this screen's memory and is never stored.
  const history = useRef([]);
  const lastInput = useRef(null);
  const ask = useCallback(
    async (input, showUser) => {
      if (showUser) setMsgs((m) => [...m, { from: 'you', text: showUser }]);
      lastInput.current = input;
      setBusy(true);
      let r;
      try {
        r = await getResponse({ emotion, lang, ...input, history: history.current });
      } catch (err) {
        r = { error: true, message: t.serverDown, detail: err.message, suggestions: ['calm', 'help'] };
      }
      setBusy(false);
      if (!r.error) {
        const said = [input.text, ...(input.chips || [])].filter(Boolean).join(' · ') || showUser || '';
        history.current = [...history.current, { role: 'child', text: said || '…' }, { role: 'buddy', text: r.message }].slice(-24);
      }
      setMsgs((m) => [...m, { from: 'buddy', ...r }]);
      if (r.storyHint) onStoryHint(r.storyHint);
      if (!r.error && settings.sound && settings.autoRead) say(r.message);
    },
    [emotion, lang, t, settings.sound, settings.autoRead, say, onStoryHint]
  );

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const intro = [emo ? emo[lang] : null, ...chips].filter(Boolean).join(' · ');
    ask({ chips }, intro || null);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: 'end', behavior: settings.reduceMotion ? 'auto' : 'smooth' });
  }, [msgs, busy, settings.reduceMotion]);

  const submit = (e) => {
    e.preventDefault();
    if (!text.trim()) return;
    const v = text.trim();
    setText('');
    ask({ text: v, chips: [] }, v);
  };

  const listen = () => {
    if (!SpeechRec) return;
    const r = new SpeechRec();
    r.lang = lang === 'ar' ? 'ar-SA' : 'en-US';
    r.onresult = (ev) => setText(ev.results[0][0].transcript);
    r.onend = () => setListening(false);
    setListening(true);
    r.start();
  };

  const actions = { calm: () => go('calm'), story: () => go('story'), help: () => go('help'), talk: () => document.getElementById('chat-input')?.focus() };

  return (
    <section aria-labelledby="h-chat" className="chat-screen">
      <div className="chat-head">
        {emo ? <EmotionShape id={emo.id} color={`var(--emo-${emo.id})`} size={48} /> : null}
        <h1 id="h-chat" ref={headingRef} tabIndex={-1} className="sr-heading">
          {emo ? emo[lang] : t.feel}
        </h1>
      </div>
      <ol className="chat" aria-live="polite" aria-relevant="additions">
        {msgs.map((m, i) => {
          const safe = m.safety?.level && m.safety.level !== 'none';
          return (
            <li key={i} className={`msg msg-${m.from} ${safe ? 'safety ' + m.safety.level : ''}`}>
              {m.from === 'buddy' && <Mascot pose={safe ? 'gentle' : 'listen'} size="avatar" />}
              <div className="msg-body">
                <span className="who">
                  {m.from === 'you' ? t.you : t.buddy}
                  {safe && (
                    <span className="safety-tag">
                      <Icon name="shield" /> {t.safetyLabel}
                    </span>
                  )}
                </span>
                <p data-testid={m.from === 'buddy' ? 'buddy-msg' : undefined}>{m.message || m.text}</p>
                {m.from === 'buddy' && (
                  <div className="msg-actions">
                    {m.adultCard && (
                      <button className="primary danger" onClick={() => onAdult(m.adultCard)} data-testid="show-adult">
                        <Icon name="help" /> {t.showAdult}
                      </button>
                    )}
                    {m.error && (
                      <button className="primary" onClick={() => ask(lastInput.current, null)} data-testid="retry">
                        {t.tryAgain}
                      </button>
                    )}
                    {!m.adultCard &&
                      m.suggestions?.map((s) => (
                        <button key={s} className="secondary" onClick={actions[s]}>
                          {t.suggestion[s]}
                        </button>
                      ))}
                    {sound && !m.error && (
                      <button className="ghost" onClick={() => say(m.message)}>
                        <Icon name="speaker" /> {t.readAloud}
                      </button>
                    )}
                  </div>
                )}
                {m.error && <small className="sources">{m.detail}</small>}
                {m.from === 'buddy' && m.sources?.length > 0 && (
                  <small className="sources">
                    {t.sources}: {m.sources.join(', ')}
                  </small>
                )}
              </div>
            </li>
          );
        })}
        {busy && (
          <li className="msg msg-buddy typing">
            <Mascot pose="listen" size="avatar" floating speaking />
            <div className="msg-body">{t.typing}</div>
          </li>
        )}
      </ol>
      <div ref={endRef} />
      <div className="quick-replies" aria-label={t.suggestion.talk}>
        {t.quickReplies.map((q) => (
          <button
            key={q.id}
            type="button"
            className="chip quick-chip"
            disabled={busy}
            onClick={() => {
              haptic(settings.reduceMotion, 10);
              ask({ text: q.text, chips: [] }, q.label);
            }}
            data-testid={`quick-${q.id}`}
          >
            <span aria-hidden="true">{q.emoji}</span> {q.label}
          </button>
        ))}
      </div>
      <form className="composer" onSubmit={submit}>
        <label htmlFor="chat-input" className="visually-hidden">
          {t.tellMore}
        </label>
        <input
          id="chat-input"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={t.tellMore}
          autoComplete="off"
          data-testid="chat-input"
        />
        {SpeechRec && (
          <button
            type="button"
            className={`secondary mic-btn ${listening ? 'listening' : ''}`}
            onClick={listen}
            aria-pressed={listening}
          >
            <span aria-hidden="true">🎙️</span> {listening ? t.listening : t.speak}
          </button>
        )}
        <button type="submit" className="primary" data-testid="chat-send">
          {t.send}
        </button>
      </form>
    </section>
  );
}

// ---------- 4. Calm ----------
function Calm({ t, settings, headingRef, say, sound }) {
  const [running, setRunning] = useState(true);
  const [pace, setPace] = useState(4);
  const [phase, setPhase] = useState('in');
  const [count, setCount] = useState(4);
  const [doneQuiet, setDoneQuiet] = useState([]);

  useEffect(() => {
    setCount(pace);
  }, [pace]);

  useEffect(() => {
    if (!running) return;
    const id = setInterval(() => {
      setCount((c) => {
        if (c > 1) return c - 1;
        setPhase((p) => {
          const next = p === 'in' ? 'out' : 'in';
          if (sound) playChime(next);
          return next;
        });
        return pace;
      });
    }, 1000);
    return () => clearInterval(id);
  }, [running, pace, sound]);

  const toggleQuiet = (q) => {
    haptic(settings.reduceMotion, 12);
    setDoneQuiet((list) => (list.includes(q) ? list.filter((x) => x !== q) : [...list, q]));
  };

  const label = phase === 'in' ? t.breatheIn : t.breatheOut;
  return (
    <section aria-labelledby="h-calm" className="calm-screen">
      <h1 id="h-calm" ref={headingRef} tabIndex={-1}>
        {t.calm}
      </h1>
      <p className="lead">{t.breathHelp}</p>
      <div className="pace-row" role="group" aria-label={t.breathPace}>
        <span className="pace-label">{t.breathPace}:</span>
        {[3, 4, 5].map((sec) => (
          <button
            key={sec}
            type="button"
            className={`pill pace-btn ${pace === sec ? 'on' : ''}`}
            aria-pressed={pace === sec}
            onClick={() => {
              haptic(settings.reduceMotion, 10);
              setPace(sec);
            }}
          >
            {sec}
            {t.secondsUnit}
          </button>
        ))}
      </div>
      <div className="breath-wrap">
        <div
          className={`breath ${phase} ${running && !settings.reduceMotion ? 'run' : ''}`}
          style={{ '--breath-dur': `${pace}s` }}
          role="img"
          aria-label={`${label} ${count}`}
          data-testid="breath-circle"
        >
          <Mascot pose="calm" size="breath" />
        </div>
        <p className="breath-text" aria-hidden="true">
          {label} <b>{count}</b>
        </p>
      </div>
      <p className="visually-hidden" aria-live="polite">
        {label}
      </p>
      <div className="row center">
        <button className="primary" onClick={() => setRunning((r) => !r)} aria-pressed={!running}>
          {running ? t.breathPause : t.breathStart}
        </button>
        {sound && (
          <button className="ghost" onClick={() => say(label)}>
            <Icon name="speaker" /> {t.readAloud}
          </button>
        )}
      </div>
      <h2>{t.quietTitle}</h2>
      <ul className="quiet">
        {t.quiet.map((q) => {
          const done = doneQuiet.includes(q);
          return (
            <li key={q}>
              <button
                type="button"
                className={`quiet-item ${done ? 'done' : ''}`}
                aria-pressed={done}
                onClick={() => toggleQuiet(q)}
              >
                <span className="quiet-check" aria-hidden="true">
                  {done ? <Icon name="check" /> : null}
                </span>
                <span className="quiet-label">{q}</span>
                {done && <span className="quiet-badge">{t.quietDone}</span>}
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

// ---------- 5. Social story practice ----------
function Story({ t, lang, headingRef, say, sound, emotion, hint }) {
  const [scenario, setScenario] = useState(hint && STORY_IDS.includes(hint) ? hint : 'join-game');
  const [name, setName] = useState('');
  const [strategy, setStrategy] = useState('breathing');
  const [story, setStory] = useState(null);
  const [page, setPage] = useState(0);
  const [answer, setAnswer] = useState(null);
  const pageRef = useRef(null);
  const emo = EMOTIONS.find((e) => e.id === emotion);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const make = async () => {
    setLoading(true);
    setError(null);
    let s;
    try {
      s = await getStory({
        scenario,
        name,
        strategy,
        lang,
        feelingLabel: emo ? emo[lang === 'ar' ? 'arN' : 'enN'] : undefined,
      });
    } catch (err) {
      setError(err.message);
      return;
    } finally {
      setLoading(false);
    }
    setStory(s);
    setPage(0);
    setAnswer(null);
    setTimeout(() => pageRef.current?.focus(), 0);
  };

  if (!story)
    return (
      <section aria-labelledby="h-story">
        <div className="screen-head">
          <Mascot pose="read" size="sm" />
          <h1 id="h-story" ref={headingRef} tabIndex={-1}>
            {t.storyPick}
          </h1>
        </div>
        <div className="scenarios" role="radiogroup" aria-labelledby="h-story">
          {STORY_IDS.map((id) => (
            <button
              key={id}
              role="radio"
              aria-checked={scenario === id}
              className={`scenario ${scenario === id ? 'selected' : ''}`}
              onClick={() => setScenario(id)}
              data-testid={`scenario-${id}`}
            >
              <span aria-hidden="true" className="scenario-emoji">
                {{ 'join-game': '⚽', 'loud-lunch': '🍽️', 'plans-change': '🗓️' }[id]}
              </span>
              <span>{t.scenarios[id]}</span>
              {scenario === id && (
                <span className="check inline" aria-hidden="true">
                  <Icon name="check" />
                </span>
              )}
            </button>
          ))}
        </div>
        <div className="form-grid">
          <label>
            {t.nameLabel}
            <input value={name} onChange={(e) => setName(e.target.value)} maxLength={20} data-testid="story-name" />
          </label>
          <label>
            {t.strategyLabel}
            <select value={strategy} onChange={(e) => setStrategy(e.target.value)}>
              {Object.entries(t.strategies).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
        </div>
        <button className="primary wide" onClick={make} disabled={loading} aria-busy={loading} data-testid="make-story">
          {loading ? t.storyLoading : t.makeStory}
        </button>
        {error && (
          <p className="notice" role="alert">
            {t.storyError} <small>{error}</small>
          </p>
        )}
      </section>
    );

  const last = page === story.pages.length;
  return (
    <section aria-labelledby="h-story2">
      <h1 id="h-story2" ref={headingRef} tabIndex={-1}>
        {story.title}
      </h1>
      {!last ? (
        <div className="story-page" ref={pageRef} tabIndex={-1} aria-live="polite" data-testid="story-page">
          <p className="page-count">
            {t.page} {page + 1} {t.of} {story.pages.length}
          </p>
          <div className="progress" aria-hidden="true">
            {story.pages.map((_, i) => (
              <span key={i} className={i <= page ? 'done' : ''} />
            ))}
          </div>
          <p className="story-text">{story.pages[page]}</p>
          {sound && (
            <button className="ghost" onClick={() => say(story.pages[page])}>
              <Icon name="speaker" /> {t.readAloud}
            </button>
          )}
        </div>
      ) : (
        <div className="story-page" ref={pageRef} tabIndex={-1}>
          <div className="screen-head">
            <Mascot pose="cheer" size="sm" />
            <h2>{t.practice}</h2>
          </div>
          <p className="story-text">{story.practice.q}</p>
          <div className="options">
            {story.practice.options.map((o, i) => (
              <button
                key={i}
                className={`option ${answer === i ? (o.good ? 'good' : 'try') : ''}`}
                onClick={() => setAnswer(i)}
                aria-pressed={answer === i}
              >
                {o.text}
              </button>
            ))}
          </div>
          {answer !== null && (
            <p className="feedback" role="status">
              {story.practice.options[answer].good ? '🌟 ' : '💡 '}
              {story.practice.options[answer].fb}
            </p>
          )}
        </div>
      )}
      <div className="row split">
        <button className="secondary" disabled={page === 0} onClick={() => setPage((p) => p - 1)}>
          {t.prev}
        </button>
        {!last && (
          <button className="primary" onClick={() => setPage((p) => p + 1)} data-testid="story-next">
            {t.next}
          </button>
        )}
      </div>
    </section>
  );
}

// ---------- 6. Safety / trusted adult ----------
function Help({ t, headingRef, adultCard, say, sound }) {
  return (
    <section aria-labelledby="h-help" className="help-screen">
      <div className="help-hero">
        <Mascot pose="gentle" size="md" alt={t.mascotGentle} floating />
        <h1 id="h-help" ref={headingRef} tabIndex={-1}>
          {t.helpTitle}
        </h1>
      </div>
      <p className="big">{t.helpBody}</p>
      <ul className="adults">
        {t.adults.map((a) => (
          <li key={a}>{a}</li>
        ))}
      </ul>
      <div className="adult-card" role="region" aria-label={t.adultTitle} data-testid="adult-card">
        <h2>
          <Icon name="shield" /> {t.adultTitle}
        </h2>
        <p>{adultCard || t.disclaimer}</p>
        <p className="emergency">{t.emergency}</p>
      </div>
      {sound && (
        <button className="ghost" onClick={() => say(t.helpBody)}>
          <Icon name="speaker" /> {t.readAloud}
        </button>
      )}
    </section>
  );
}

// ---------- 7. Settings ----------
function Settings({ t, lang, headingRef, settings, setSettings, setLang }) {
  const set = (k, v) => setSettings((s) => ({ ...s, [k]: v }));
  const rows = [
    { k: 'sound', hint: t.soundHint },
    { k: 'autoRead', hint: t.autoReadHint, disabled: !settings.sound },
    { k: 'reduceMotion', hint: t.reduceMotionHint },
    { k: 'lowStim', hint: t.lowStimHint },
    { k: 'bigText', hint: t.bigTextHint },
  ];
  return (
    <section aria-labelledby="h-settings">
      <h1 id="h-settings" ref={headingRef} tabIndex={-1}>
        {t.settings}
      </h1>
      <ul className="settings-list">
        {rows.map((r) => (
          <li key={r.k}>
            <label className={`switch-row ${r.disabled ? 'off' : ''}`}>
              <span className="switch-text">
                <span className="switch-label">{r.k === 'sound' ? t.sound : t[r.k]}</span>
                <span className="switch-hint" id={`hint-${r.k}`}>
                  {r.hint}
                </span>
              </span>
              <input
                type="checkbox"
                role="switch"
                checked={settings[r.k] && !r.disabled}
                disabled={r.disabled}
                aria-describedby={`hint-${r.k}`}
                onChange={(e) => set(r.k, e.target.checked)}
                data-testid={`setting-${r.k}`}
              />
              <span className="switch-state" aria-hidden="true">
                {settings[r.k] && !r.disabled ? (lang === 'ar' ? 'تشغيل' : 'On') : lang === 'ar' ? 'إيقاف' : 'Off'}
              </span>
            </label>
          </li>
        ))}
      </ul>
      <h2 id="h-lang">{t.languageTitle}</h2>
      <div className="segmented" role="radiogroup" aria-labelledby="h-lang">
        {[
          ['en', 'English'],
          ['ar', 'العربية'],
        ].map(([code, label]) => (
          <button key={code} role="radio" aria-checked={lang === code} lang={code} className={lang === code ? 'on' : ''} onClick={() => setLang(code)}>
            {lang === code && <Icon name="check" />} {label}
          </button>
        ))}
      </div>
      <h2>{t.about}</h2>
      <p className="mode">{t.modeAi}</p>
      <p className="fine">{t.disclaimer}</p>
      <p className="fine">{t.demoNote}</p>
    </section>
  );
}
