import { Link } from 'react-router-dom';
import './AuthLayout.css';

const DOT_COLORS = ['#d97757', '#6a9bcc', '#c0ff00'];
const RING_DOTS = Array.from({ length: 12 }, (_, i) => {
  const rad = (i * 30 * Math.PI) / 180;
  return { x: 200 + 130 * Math.sin(rad), y: 200 - 130 * Math.cos(rad), color: DOT_COLORS[i % 3] };
});

function BrandMark({ size = 44 }) {
  return (
    <svg viewBox="0 0 400 400" width={size} height={size}>
      {RING_DOTS.map((d, i) => (
        <circle key={i} cx={d.x} cy={d.y} r="22" fill={d.color} opacity="0.9" />
      ))}
      <circle cx="200" cy="200" r="30" fill="#c9a227" />
    </svg>
  );
}

export default function AuthLayout({ children, title, subtitle }) {
  return (
    <div className="auth-root">
      <div className="auth-card">
        <Link data-testid="auth-logo-home" to="/" className="auth-logo" aria-label="LLM Fusion home">
          <BrandMark size={44} />
          <span className="auth-logo-name">LLM Fusion</span>
        </Link>
        <h1 className="auth-title">{title}</h1>
        {subtitle && <p className="auth-subtitle">{subtitle}</p>}
        {children}
      </div>
    </div>
  );
}
