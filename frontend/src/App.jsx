import { useEffect, useRef, useState, useCallback } from 'react';
import { EMOTIONS, CHIPS, T } from './i18n.js';
import { getResponse, getStory, serverConfigured } from './engine/api.js';
import { STORY_IDS } from './engine/engine.js';

// ---------- speech helpers (optional, browser-provided) ----------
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
const SpeechRec = typeof window !== 'undefined' && (window.SpeechRecognition || window.webkitSpeechRecognition);

const prefersReducedMotion = () =>
  typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

export default function App() {
  const [lang, setLang] = useState('en');
  const [screen, setScreen] = useState('home');
  const [settings, setSettings] = useState({
    lowStim: false,
    reduceMotion: prefersReducedMotion(),
    bigText: false,
    autoRead: false,
  });
  const [showSettings, setShowSettings] = useState(false);
  const [emotion, setEmotion] = useState(null);
  const [chips, setChips] = useState([]);
  const [adultCard, setAdultCard] = useState(null);
  const [storyHint, setStoryHint] = useState(null);
  const t = T[lang];
  const headingRef = useRef(null);

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr';
    document.title = lang === 'ar' ? 'Embrace — رفيقك الهادئ' : 'Embrace — your calm companion';
  }, [lang]);

  // Move focus to the new screen heading for keyboard and screen-reader users.
  useEffect(() => {
    headingRef.current?.focus();
  }, [screen]);

  const go = useCallback((s) => setScreen(s), []);
  const say = useCallback((text) => speak(text, lang), [lang]);

  const cls = [
    'app',
    settings.lowStim && 'low-stim',
    settings.reduceMotion && 'reduce-motion',
    settings.bigText && 'big-text',
  ]
    .filter(Boolean)
    .join(' ');

  const screens = {
    home: <Home t={t} go={go} headingRef={headingRef} />,
    feelings: (
      <Feelings
        t={t}
        lang={lang}
        headingRef={headingRef}
        onDone={(e, c) => {
          setEmotion(e);
          setChips(c);
          go('chat');
        }}
      />
    ),
    chat: (
      <Chat
        t={t}
        lang={lang}
        emotion={emotion}
        chips={chips}
        settings={settings}
        say={say}
        headingRef={headingRef}
        go={go}
        onAdult={(card) => {
          setAdultCard(card);
          go('help');
        }}
        onStoryHint={setStoryHint}
      />
    ),
    calm: <Calm t={t} settings={settings} headingRef={headingRef} say={say} />,
    story: <Story t={t} lang={lang} headingRef={headingRef} say={say} emotion={emotion} hint={storyHint} />,
    help: <Help t={t} headingRef={headingRef} adultCard={adultCard} say={say} />,
  };

  return (
    <div className={cls}>
      <a className="skip" href="#main">
        {t.skip}
      </a>
      <header className="topbar">
        <button className="brand" onClick={() => go('home')} aria-label={t.home}>
          <span aria-hidden="true" className="logo">
            🤍
          </span>
          <span>
            <strong>{t.appName}</strong>
            <small>{t.tagline}</small>
          </span>
        </button>
        <div className="top-actions">
          <button
            className="pill"
            onClick={() => setLang(lang === 'en' ? 'ar' : 'en')}
            aria-label={lang === 'en' ? 'Switch to Arabic' : 'التبديل إلى الإنجليزية'}
            data-testid="lang-toggle"
          >
            🌐 {t.language}
          </button>
          <button
            className="pill"
            aria-expanded={showSettings}
            aria-controls="settings-panel"
            onClick={() => setShowSettings((s) => !s)}
          >
            ⚙️ {t.settings}
          </button>
        </div>
      </header>

      {showSettings && (
        <section id="settings-panel" className="settings" aria-label={t.settings}>
          {['lowStim', 'reduceMotion', 'bigText', 'autoRead'].map((k) => (
            <label key={k} className="toggle">
              <input
                type="checkbox"
                checked={settings[k]}
                onChange={(e) => setSettings({ ...settings, [k]: e.target.checked })}
              />
              <span>{t[k]}</span>
            </label>
          ))}
          <p className="mode">
            {serverConfigured ? `🛰️ ${t.modeServer}` : `🔒 ${t.modeOffline}`}
          </p>
        </section>
      )}

      <main id="main">
        {screen !== 'home' && (
          <button className="back" onClick={() => go('home')}>
            <span aria-hidden="true">{lang === 'ar' ? '→' : '←'}</span> {t.home}
          </button>
        )}
        {screens[screen]}
      </main>

      <footer className="foot">
        <p>{t.disclaimer}</p>
        <p>{t.demoNote}</p>
      </footer>
    </div>
  );
}

// ---------- Home ----------
function Home({ t, go, headingRef }) {
  const tiles = [
    { id: 'feelings', icon: '😊', title: t.feel, sub: t.feelSub, tone: 'teal' },
    { id: 'calm', icon: '🫧', title: t.calm, sub: t.calmSub, tone: 'blue' },
    { id: 'story', icon: '📖', title: t.story, sub: t.storySub, tone: 'sand' },
    { id: 'help', icon: '🤝', title: t.help, sub: t.helpSub, tone: 'coral' },
  ];
  return (
    <section aria-labelledby="h-home">
      <div className="hero">
        <div className="buddy" aria-hidden="true">
          🫶
        </div>
        <h1 id="h-home" ref={headingRef} tabIndex={-1}>
          {t.hello}
        </h1>
      </div>
      <div className="tiles">
        {tiles.map((x) => (
          <button key={x.id} className={`tile ${x.tone}`} onClick={() => go(x.id)} data-testid={`tile-${x.id}`}>
            <span className="tile-icon" aria-hidden="true">
              {x.icon}
            </span>
            <span className="tile-title">{x.title}</span>
            <span className="tile-sub">{x.sub}</span>
          </button>
        ))}
      </div>
    </section>
  );
}

// ---------- Feelings ----------
function Feelings({ t, lang, onDone, headingRef }) {
  const [sel, setSel] = useState(null);
  const [chips, setChips] = useState([]);
  const toggle = (id) => setChips((c) => (c.includes(id) ? c.filter((x) => x !== id) : [...c, id]));
  return (
    <section aria-labelledby="h-feel">
      <h1 id="h-feel" ref={headingRef} tabIndex={-1}>
        {t.pickFeeling}
      </h1>
      <div className="emotions" role="radiogroup" aria-labelledby="h-feel">
        {EMOTIONS.map((e) => (
          <button
            key={e.id}
            role="radio"
            aria-checked={sel === e.id}
            className={`emotion ${sel === e.id ? 'selected' : ''}`}
            style={{ '--card': e.color }}
            onClick={() => setSel(e.id)}
            data-testid={`emotion-${e.id}`}
          >
            <span className="emo" aria-hidden="true">
              {e.emoji}
            </span>
            <span className="emo-label">{e[lang]}</span>
            {sel === e.id && (
              <span className="check" aria-hidden="true">
                ✓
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
          <button
            className="primary"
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
        </>
      )}
    </section>
  );
}

// ---------- Chat ----------
function Chat({ t, lang, emotion, chips, settings, say, headingRef, go, onAdult, onStoryHint }) {
  const [msgs, setMsgs] = useState([]);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [listening, setListening] = useState(false);
  const started = useRef(false);
  const emo = EMOTIONS.find((e) => e.id === emotion);

  const ask = useCallback(
    async (input, showUser) => {
      if (showUser) setMsgs((m) => [...m, { from: 'you', text: showUser }]);
      setBusy(true);
      const r = await getResponse({ emotion, lang, ...input });
      setBusy(false);
      setMsgs((m) => [...m, { from: 'buddy', ...r }]);
      if (r.storyHint) onStoryHint(r.storyHint);
      if (settings.autoRead) say(r.message);
    },
    [emotion, lang, settings.autoRead, say, onStoryHint]
  );

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const intro = [emo ? `${emo.emoji} ${emo[lang]}` : null, ...chips].filter(Boolean).join(' · ');
    ask({ chips }, intro || null);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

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
    <section aria-labelledby="h-chat">
      <h1 id="h-chat" ref={headingRef} tabIndex={-1} className="sr-heading">
        {emo ? `${emo.emoji} ${emo[lang]}` : t.feel}
      </h1>
      <ol className="chat" aria-live="polite" aria-relevant="additions">
        {msgs.map((m, i) => (
          <li key={i} className={`msg msg-${m.from} ${m.safety?.level && m.safety.level !== 'none' ? 'safety ' + m.safety.level : ''}`}>
            <span className="who">{m.from === 'you' ? t.you : t.buddy}</span>
            {m.safety?.level && m.safety.level !== 'none' && (
              <span className="safety-tag" role="img" aria-label="Safety message">
                🛟
              </span>
            )}
            <p data-testid={m.from === 'buddy' ? 'buddy-msg' : undefined}>{m.message || m.text}</p>
            {m.from === 'buddy' && (
              <div className="msg-actions">
                <button className="ghost" onClick={() => say(m.message)}>
                  🔊 {t.readAloud}
                </button>
                {m.adultCard && (
                  <button className="primary danger" onClick={() => onAdult(m.adultCard)} data-testid="show-adult">
                    🤝 {t.showAdult}
                  </button>
                )}
                {!m.adultCard &&
                  m.suggestions?.map((s) => (
                    <button key={s} className="secondary" onClick={actions[s]}>
                      {t.suggestion[s]}
                    </button>
                  ))}
              </div>
            )}
            {m.from === 'buddy' && m.sources?.length > 0 && (
              <small className="sources">
                {t.sources}: {m.sources.join(', ')} · {m.mode}
              </small>
            )}
          </li>
        ))}
        {busy && <li className="msg msg-buddy typing">{t.typing}</li>}
      </ol>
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
          <button type="button" className="secondary" onClick={listen} aria-pressed={listening}>
            🎤 {listening ? t.listening : t.speak}
          </button>
        )}
        <button type="submit" className="primary" data-testid="chat-send">
          {t.send}
        </button>
      </form>
    </section>
  );
}

// ---------- Calm ----------
function Calm({ t, settings, headingRef, say }) {
  const [running, setRunning] = useState(true);
  const [phase, setPhase] = useState('in');
  const [count, setCount] = useState(4);
  useEffect(() => {
    if (!running) return;
    const id = setInterval(() => {
      setCount((c) => {
        if (c > 1) return c - 1;
        setPhase((p) => (p === 'in' ? 'out' : 'in'));
        return 4;
      });
    }, 1000);
    return () => clearInterval(id);
  }, [running]);
  const label = phase === 'in' ? t.breatheIn : t.breatheOut;
  return (
    <section aria-labelledby="h-calm" className="calm-screen">
      <h1 id="h-calm" ref={headingRef} tabIndex={-1}>
        {t.calm}
      </h1>
      <div className="breath-wrap">
        <div
          className={`breath ${phase} ${running ? 'run' : ''}`}
          role="img"
          aria-label={`${label} ${count}`}
          data-testid="breath-circle"
        >
          <span className="breath-text" aria-hidden="true">
            {label}
            <b>{count}</b>
          </span>
        </div>
      </div>
      <p className="visually-hidden" aria-live="polite">
        {label}
      </p>
      <div className="row center">
        <button className="primary" onClick={() => setRunning((r) => !r)} aria-pressed={!running}>
          {running ? `⏸ ${t.breathPause}` : `▶ ${t.breathStart}`}
        </button>
        <button className="ghost" onClick={() => say(label)}>
          🔊 {t.readAloud}
        </button>
      </div>
      <h2>{t.quietTitle}</h2>
      <ul className="quiet">
        {t.quiet.map((q) => (
          <li key={q}>
            <span aria-hidden="true">🌿</span> {q}
          </li>
        ))}
      </ul>
    </section>
  );
}

// ---------- Story ----------
function Story({ t, lang, headingRef, say, emotion, hint }) {
  const [scenario, setScenario] = useState(hint && STORY_IDS.includes(hint) ? hint : 'join-game');
  const [name, setName] = useState('');
  const [strategy, setStrategy] = useState('breathing');
  const [story, setStory] = useState(null);
  const [page, setPage] = useState(0);
  const [answer, setAnswer] = useState(null);
  const pageRef = useRef(null);
  const emo = EMOTIONS.find((e) => e.id === emotion);

  const make = async () => {
    const s = await getStory({
      scenario,
      name,
      strategy,
      lang,
      feelingLabel: emo ? emo[lang === 'ar' ? 'arN' : 'enN'] : undefined,
    });
    setStory(s);
    setPage(0);
    setAnswer(null);
    setTimeout(() => pageRef.current?.focus(), 0);
  };

  if (!story)
    return (
      <section aria-labelledby="h-story">
        <h1 id="h-story" ref={headingRef} tabIndex={-1}>
          {t.storyPick}
        </h1>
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
              <span aria-hidden="true">{{ 'join-game': '⚽', 'loud-lunch': '🍽️', 'plans-change': '🗓️' }[id]}</span>
              {t.scenarios[id]}
              {scenario === id && <span aria-hidden="true"> ✓</span>}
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
        <button className="primary" onClick={make} data-testid="make-story">
          ✨ {t.makeStory}
        </button>
      </section>
    );

  const last = page === story.pages.length;
  return (
    <section aria-labelledby="h-story2">
      <h1 id="h-story2" ref={headingRef} tabIndex={-1}>
        📖 {story.title}
      </h1>
      {!last ? (
        <div className="story-page" ref={pageRef} tabIndex={-1} aria-live="polite" data-testid="story-page">
          <p className="page-count">
            {t.page} {page + 1} {t.of} {story.pages.length}
          </p>
          <p className="story-text">{story.pages[page]}</p>
          <button className="ghost" onClick={() => say(story.pages[page])}>
            🔊 {t.readAloud}
          </button>
        </div>
      ) : (
        <div className="story-page" ref={pageRef} tabIndex={-1}>
          <h2>{t.practice}</h2>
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
      <div className="row">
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

// ---------- Help ----------
function Help({ t, headingRef, adultCard, say }) {
  return (
    <section aria-labelledby="h-help" className="help-screen">
      <h1 id="h-help" ref={headingRef} tabIndex={-1}>
        🤝 {t.helpTitle}
      </h1>
      <p className="big">{t.helpBody}</p>
      <ul className="adults">
        {t.adults.map((a) => (
          <li key={a}>{a}</li>
        ))}
      </ul>
      <div className="adult-card" role="region" aria-label={t.adultTitle} data-testid="adult-card">
        <h2>{t.adultTitle}</h2>
        <p>{adultCard || t.disclaimer}</p>
        <p className="emergency">{t.emergency}</p>
      </div>
      <button className="ghost" onClick={() => say(t.helpBody)}>
        🔊 {t.readAloud}
      </button>
    </section>
  );
}
