import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import './ChairmanFollowup.css';

/**
 * Renders a turn-2+ follow-up answered by the chairman directly (Option B).
 *
 * Design intent:
 *   - The answer is the primary content. It renders cleanly in the bubble
 *     with a small "Chairman" attribution chip above it.
 *   - When the chairman suggested a council rerun (and the user hasn't
 *     decided), a low-contrast secondary affordance sits below the answer
 *     as a single-line collapsed chip. Clicking expands an inline panel
 *     with the rationale, the rewritten question, and two actions.
 *   - After the user decides, the chip collapses to a confirmation line.
 *
 * UX principles applied:
 *   - Progressive disclosure: rationale + rewritten question hidden by
 *     default; one click reveals them.
 *   - Visual hierarchy: answer reads first; escalation is secondary.
 *   - Fitts's Law: primary action is a solid button; secondary is a text
 *     link so the eye picks the recommended action first.
 *   - Plain language: "Want a deeper take from the full council?" instead
 *     of system-speak ("Rerun the council").
 */
export default function ChairmanFollowup({
  content,
  suggestsCouncilRerun,
  rewrittenQuestion,
  rationale,
  escalationAccepted,         // null = not asked yet; true = approved; false = declined
  onCouncilRerun,             // ({ accepted: bool }) => Promise
  rerunInFlight = false,
}) {
  const [expanded, setExpanded] = useState(false);
  const [busy, setBusy] = useState(false);

  const decided = escalationAccepted !== null && escalationAccepted !== undefined;
  const showAffordance = suggestsCouncilRerun && !decided;

  const handleAccept = async () => {
    if (busy || rerunInFlight) return;
    setBusy(true);
    try { await onCouncilRerun({ accepted: true }); }
    finally { setBusy(false); }
  };
  const handleDecline = async () => {
    if (busy || rerunInFlight) return;
    setBusy(true);
    try { await onCouncilRerun({ accepted: false }); }
    finally { setBusy(false); }
  };

  return (
    <div className="chairman-bubble">
      <div className="chairman-attribution">
        <span className="chairman-chip">Chairman</span>
      </div>

      <div className="markdown-content chairman-answer">
        <ReactMarkdown>{content || ''}</ReactMarkdown>
      </div>

      {showAffordance && (
        <div className="rerun-block">
          <div className="rerun-divider" aria-hidden="true" />
          {!expanded ? (
            <button
              data-testid="chairman-followup-expand"
              type="button"
              className="rerun-chip"
              onClick={() => setExpanded(true)}
              aria-expanded="false"
            >
              <span className="rerun-chip-label">
                Want a deeper take from the full council?
              </span>
              <span className="rerun-chip-chevron" aria-hidden="true">⌄</span>
            </button>
          ) : (
            <div className="rerun-panel" role="region" aria-label="Council rerun options">
              {rationale && (
                <p className="rerun-rationale">
                  Here's why I think it would help: {rationale}
                </p>
              )}
              {rewrittenQuestion && (
                <div className="rerun-rewrite-frame">
                  <div className="rerun-rewrite-label">I'd ask the council this:</div>
                  <blockquote className="rerun-rewrite">{rewrittenQuestion}</blockquote>
                </div>
              )}
              <div className="rerun-actions">
                <button
                  data-testid="chairman-followup-accept"
                  type="button"
                  className="rerun-btn-primary"
                  disabled={busy || rerunInFlight}
                  onClick={handleAccept}
                >
                  {busy || rerunInFlight ? 'Asking the council…' : 'Ask the council'}
                </button>
                <button
                  data-testid="chairman-followup-decline"
                  type="button"
                  className="rerun-btn-link"
                  disabled={busy || rerunInFlight}
                  onClick={handleDecline}
                >
                  Not now
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {decided && suggestsCouncilRerun && (
        <div className={`rerun-decided ${escalationAccepted ? 'is-accepted' : 'is-declined'}`}>
          {escalationAccepted
            ? '✓ Council asked — see the next turn.'
            : 'Stayed with this answer.'}
        </div>
      )}
    </div>
  );
}
