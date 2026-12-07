import { useEffect, useRef, useState } from 'react';

// Embrace companion. Poses are cropped from the supplied character sheet
// ("3D shape removed background.png"), upscaled 4x with Real-ESRGAN (anime model)
// and resized to public/mascot/*.png: 600x642 transparent PNGs, about 250 KB each.
const BASE = import.meta.env.BASE_URL;

export const POSES = ['hello', 'happy', 'cheer', 'calm', 'listen', 'gentle', 'read'];

export default function Mascot({
  pose = 'happy',
  size = 'md',
  alt = '',
  className = '',
  floating = false,
  interactive = false,
  speaking = false,
  onInteract,
  interactLabel,
}) {
  const [tilt, setTilt] = useState({ rx: 0, ry: 0 });
  const [popping, setPopping] = useState(false);
  const [reactPose, setReactPose] = useState(null);
  const timerRef = useRef(null);

  useEffect(() => () => clearTimeout(timerRef.current), []);

  const activePose = reactPose || (POSES.includes(pose) ? pose : 'happy');

  const handlePointerMove = (e) => {
    if (!interactive) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const x = (e.clientX - rect.left) / rect.width - 0.5;
    const y = (e.clientY - rect.top) / rect.height - 0.5;
    setTilt({ rx: (-y * 16).toFixed(2), ry: (x * 18).toFixed(2) });
  };

  const resetTilt = () => {
    if (tilt.rx !== 0 || tilt.ry !== 0) setTilt({ rx: 0, ry: 0 });
  };

  const triggerInteract = () => {
    if (!interactive) return;
    setPopping(false);
    requestAnimationFrame(() => setPopping(true));
    setReactPose((prev) => (prev === 'cheer' ? 'happy' : 'cheer'));
    clearTimeout(timerRef.current);
    timerRef.current = setTimeout(() => {
      setPopping(false);
      setReactPose(null);
    }, 1100);
    onInteract?.();
  };

  const classes = [
    'mascot',
    `mascot-${size}`,
    floating && 'mascot-float',
    interactive && 'mascot-interactive',
    speaking && 'mascot-speaking',
    popping && 'mascot-pop',
    className,
  ]
    .filter(Boolean)
    .join(' ');

  const tiltStyle = interactive
    ? { '--rx': `${tilt.rx}deg`, '--ry': `${tilt.ry}deg` }
    : undefined;

  const content = (
    <>
      <span className="mascot-aura" aria-hidden="true" />
      <span className="mascot-stage" style={tiltStyle}>
        <img
          src={`${BASE}mascot/${activePose}.png`}
          alt={interactive ? '' : alt}
          aria-hidden={interactive || !alt ? 'true' : undefined}
          width="300"
          height="322"
          decoding="async"
          draggable="false"
        />
      </span>
      {(floating || interactive) && <span className="mascot-shadow" aria-hidden="true" />}
      {interactive && (
        <span className="mascot-sparkles" aria-hidden="true">
          <span className="sparkle s1">✦</span>
          <span className="sparkle s2">✦</span>
          <span className="sparkle s3">✦</span>
        </span>
      )}
    </>
  );

  if (interactive) {
    return (
      <button
        type="button"
        className={classes}
        onClick={triggerInteract}
        onPointerMove={handlePointerMove}
        onPointerLeave={resetTilt}
        onPointerCancel={resetTilt}
        aria-label={interactLabel || alt}
        data-testid="mascot-interactive"
      >
        {content}
      </button>
    );
  }

  return <span className={classes}>{content}</span>;
}
