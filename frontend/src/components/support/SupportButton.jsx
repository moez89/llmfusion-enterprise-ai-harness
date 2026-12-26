import { useState } from 'react';
import SupportPanel from './SupportPanel';
import './SupportButton.css';

/**
 * Floating round Help button + the chat panel it opens. Mounted once at the
 * top of the authenticated app so it's available on every `/app/*` route.
 */
export default function SupportButton() {
  const [open, setOpen] = useState(false);

  return (
    <>
      <button
        data-testid="support-fab"
        className="support-fab"
        aria-label={open ? 'Close support chat' : 'Open support chat'}
        onClick={() => setOpen(o => !o)}
      >
        {open ? (
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <line x1="18" y1="6" x2="6" y2="18" />
            <line x1="6" y1="6" x2="18" y2="18" />
          </svg>
        ) : (
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z" />
          </svg>
        )}
      </button>
      {open && <SupportPanel onClose={() => setOpen(false)} />}
    </>
  );
}
