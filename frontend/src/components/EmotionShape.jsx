// Soft, hand-drawn-style emotion shapes. Original SVG paths, inspired by the
// "feelings" reference (each feeling gets its own silhouette, not only its own colour),
// so meaning never depends on colour alone: shape + face + text label.
const SHAPES = {
  happy: 'M60 92 C30 74 10 58 10 36 C10 20 22 10 36 10 C47 10 55 16 60 24 C65 16 73 10 84 10 C98 10 110 20 110 36 C110 58 90 74 60 92Z',
  calm: 'M14 50 C14 24 34 8 60 8 C86 8 106 24 106 50 L106 80 C106 90 96 92 92 85 C88 78 80 78 76 85 C72 92 64 92 60 85 C56 78 48 78 44 85 C40 92 32 92 28 85 C24 78 14 82 14 80Z',
  sad: 'M10 70 C10 30 30 12 60 12 C90 12 110 30 110 70 C110 86 100 90 60 90 C20 90 10 86 10 70Z',
  angry: 'M14 60 C14 42 19 28 26 14 C32 22 38 26 44 26 C48 18 54 10 60 6 C66 10 72 18 76 26 C82 26 88 22 94 14 C101 28 106 42 106 60 C106 80 86 92 60 92 C34 92 14 80 14 60Z',
  worried: 'M30 84 C16 84 8 74 10 62 C4 54 8 40 20 38 C20 24 34 14 46 20 C52 10 68 10 74 20 C86 14 100 24 98 38 C110 42 114 56 106 64 C110 76 100 86 88 84 C80 92 64 92 58 86 C50 92 36 92 30 84Z',
  scared: 'M60 10 C80 8 100 20 104 42 C108 62 96 86 72 90 C52 94 22 90 14 66 C6 44 22 12 60 10Z',
  overwhelmed: 'M28 30 C18 30 10 22 14 14 C18 6 30 8 36 16 C44 12 76 12 84 16 C90 8 102 6 106 14 C110 22 102 30 92 30 C100 40 104 52 102 64 C98 84 80 92 60 92 C40 92 22 84 18 64 C16 52 20 40 28 30Z',
  lonely: 'M10 56 C10 36 32 22 60 22 C88 22 110 36 110 56 C110 76 88 88 60 88 C32 88 10 76 10 56Z',
  confused: 'M20 30 C30 14 52 22 62 14 C76 4 100 14 104 34 C108 52 96 56 100 70 C104 86 82 94 64 88 C50 84 40 92 26 86 C10 78 16 62 12 50 C10 42 14 36 20 30Z',
};

// Simple faces: stroke-only, in ink colour.
const FACES = {
  happy: (
    <>
      <path d="M42 42 L50 46 L42 50" />
      <path d="M78 42 L70 46 L78 50" />
      <path d="M52 56 Q60 64 68 56" />
    </>
  ),
  calm: (
    <>
      <path d="M38 44 Q44 50 50 44" />
      <path d="M70 44 Q76 50 82 44" />
      <path d="M54 58 Q60 63 66 58" />
    </>
  ),
  sad: (
    <>
      <circle cx="44" cy="48" r="2.5" className="dot" />
      <circle cx="76" cy="48" r="2.5" className="dot" />
      <path d="M44 54 L44 64" />
      <path d="M52 66 Q60 60 68 66" />
    </>
  ),
  angry: (
    <>
      <path d="M38 46 L50 52" />
      <path d="M82 46 L70 52" />
      <path d="M52 68 Q60 62 68 68" />
    </>
  ),
  worried: (
    <>
      <circle cx="46" cy="50" r="3" className="dot" />
      <circle cx="74" cy="50" r="3" className="dot" />
      <path d="M50 64 Q55 60 60 64 Q65 68 70 64" />
    </>
  ),
  scared: (
    <>
      <circle cx="44" cy="46" r="6" />
      <circle cx="76" cy="46" r="6" />
      <ellipse cx="60" cy="66" rx="4" ry="5" />
    </>
  ),
  overwhelmed: (
    <>
      <circle cx="44" cy="52" r="6" />
      <circle cx="44" cy="52" r="2" className="dot" />
      <circle cx="76" cy="52" r="6" />
      <circle cx="76" cy="52" r="2" className="dot" />
      <path d="M48 70 L52 67 L56 70 L60 67 L64 70 L68 67 L72 70" />
    </>
  ),
  lonely: (
    <>
      <circle cx="46" cy="52" r="2.5" className="dot" />
      <circle cx="74" cy="52" r="2.5" className="dot" />
      <path d="M54 66 L66 66" />
    </>
  ),
  confused: (
    <>
      <path d="M38 40 Q44 34 50 40" />
      <circle cx="44" cy="48" r="2.5" className="dot" />
      <circle cx="76" cy="50" r="2.5" className="dot" />
      <path d="M52 66 L68 62" />
    </>
  ),
};

export default function EmotionShape({ id, color, size = 96 }) {
  const path = SHAPES[id] || SHAPES.lonely;
  return (
    <svg
      className="emotion-shape"
      viewBox="0 0 120 100"
      width={size}
      height={(size * 100) / 120}
      aria-hidden="true"
      focusable="false"
    >
      <path d={path} fill={color} className="shape-fill" />
      <path d={path} fill="none" stroke="#ffffff" strokeWidth="3" opacity="0.48" />
      <ellipse cx="42" cy="28" rx="14" ry="6" fill="#ffffff" opacity="0.38" transform="rotate(-16 42 28)" className="shape-gloss" />
      <g className="face" fill="none" stroke="currentColor" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round">
        {FACES[id] || FACES.lonely}
      </g>
    </svg>
  );
}
