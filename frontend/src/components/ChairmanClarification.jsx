import React from 'react';
import ReactMarkdown from 'react-markdown';
import './ChairmanClarification.css';

/**
 * Rendered when the chairman screened a turn-1 question and decided it needs
 * more context before the council fires. The user replies in the normal
 * composer; the next send re-enters the clarifier loop.
 */
export default function ChairmanClarification({ content, clarifyingQuestions = [], roundNumber }) {
  // Prefer the structured list when present (renders as proper bullets);
  // fall back to the chairman's prose content if for some reason the list is
  // empty (e.g. legacy row, parse miss on the backend).
  const hasStructured = Array.isArray(clarifyingQuestions) && clarifyingQuestions.length > 0;
  return (
    <div className="chairman-clarification">
      <div className="chairman-label">
        <span className="chairman-pill">Chairman</span>
        {roundNumber > 1 && (
          <span className="chairman-round">round {roundNumber} of 2</span>
        )}
      </div>
      {hasStructured ? (
        <>
          <p className="chairman-preamble">
            Before I take this to the council, I'd like to clarify a few things:
          </p>
          <ul className="clarifying-questions">
            {clarifyingQuestions.map((q, i) => (
              <li key={i}>{q}</li>
            ))}
          </ul>
        </>
      ) : (
        <div className="markdown-content">
          <ReactMarkdown>{content || ''}</ReactMarkdown>
        </div>
      )}
      <p className="chairman-hint">
        Reply below and I'll forward your refined question to the council.
      </p>
    </div>
  );
}
