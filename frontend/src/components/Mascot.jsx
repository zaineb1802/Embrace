// Embrace companion. Poses are cropped from the supplied character sheet
// ("3D shape.jpg") into public/mascot/*.webp (300px wide, about 10 KB each).
const BASE = import.meta.env.BASE_URL;

export const POSES = ['hello', 'happy', 'cheer', 'calm', 'listen', 'gentle', 'read'];

export default function Mascot({ pose = 'happy', size = 'md', alt = '', className = '' }) {
  return (
    <span className={`mascot mascot-${size} ${className}`}>
      <img
        src={`${BASE}mascot/${POSES.includes(pose) ? pose : 'happy'}.webp`}
        alt={alt}
        aria-hidden={alt ? undefined : 'true'}
        width="300"
        height="322"
        decoding="async"
        draggable="false"
      />
    </span>
  );
}
