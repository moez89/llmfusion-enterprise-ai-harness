import './BrandMark.css';

/* Project brand mark: a ring of 12 colored dots orbiting a gold center.
   `animated` accepts:
     - false      → static (no rotation)
     - 'idle'     → slow rotation (~20s/rev), conveys "council is active"
     - true       → fast rotation (~6s/rev),  conveys "council is working"
*/

const DOT_COLORS = ['#d97757', '#6a9bcc', '#c0ff00'];
const RING_DOTS = Array.from({ length: 12 }, (_, i) => {
  const rad = (i * 30 * Math.PI) / 180;
  return { x: 200 + 130 * Math.sin(rad), y: 200 - 130 * Math.cos(rad), color: DOT_COLORS[i % 3] };
});

export default function BrandMark({ size = 28, animated = false }) {
  const ringClass = animated === 'idle'
    ? 'brandmark-ring idling'
    : animated
      ? 'brandmark-ring orbiting'
      : 'brandmark-ring';
  return (
    <svg viewBox="0 0 400 400" width={size} height={size} style={{ flexShrink: 0 }}>
      <g className={ringClass}>
        {RING_DOTS.map((d, i) => (
          <circle key={i} cx={d.x} cy={d.y} r="22" fill={d.color} opacity="0.9" />
        ))}
      </g>
      <circle cx="200" cy="200" r="30" fill="#c9a227" />
    </svg>
  );
}
