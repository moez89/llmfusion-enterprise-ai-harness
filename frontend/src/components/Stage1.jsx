import { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import './Stage1.css';

export default function Stage1({ responses, streaming = false }) {
  const [activeTab, setActiveTab] = useState(0);

  if (!responses || responses.length === 0) {
    return null;
  }

  // Guard against the active model's tab disappearing as the live roster grows.
  const active = Math.min(activeTab, responses.length - 1);
  const current = responses[active];

  return (
    <div className="stage stage1">
      <h3 className="stage-title">
        Stage 1: Individual Responses{streaming ? ' (live)' : ''}
      </h3>

      <div className="tabs">
        {responses.map((resp, index) => (
          <button
            key={index}
            data-testid="stage1-tab"
            className={`tab ${active === index ? 'active' : ''}`}
            onClick={() => setActiveTab(index)}
          >
            {resp.model.split('/')[1] || resp.model}
          </button>
        ))}
      </div>

      <div className="tab-content">
        <div className="model-name">{current.model}</div>
        {streaming ? (
          <div className="response-text streaming-text">
            {current.response}
            <span className="streaming-cursor" aria-hidden="true" />
          </div>
        ) : (
          <div className="response-text markdown-content">
            <ReactMarkdown>{current.response}</ReactMarkdown>
          </div>
        )}
      </div>
    </div>
  );
}
