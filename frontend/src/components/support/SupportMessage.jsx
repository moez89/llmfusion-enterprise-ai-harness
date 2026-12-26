import ReactMarkdown from 'react-markdown';

/* Resolve [[guide:<id>]] markers in Alex's replies and render the matching
   guide inline. Guides are loaded once by the parent panel. */
function renderWithGuides(content, guides) {
  if (!content) return null;
  const parts = [];
  const regex = /\[\[guide:([a-z0-9-]+)\]\]/g;
  let lastIdx = 0;
  let match;
  let key = 0;
  while ((match = regex.exec(content)) !== null) {
    if (match.index > lastIdx) {
      parts.push({ type: 'md', text: content.slice(lastIdx, match.index), key: key++ });
    }
    const guide = guides.find(g => g.id === match[1]);
    if (guide) parts.push({ type: 'guide', guide, key: key++ });
    lastIdx = match.index + match[0].length;
  }
  if (lastIdx < content.length) {
    parts.push({ type: 'md', text: content.slice(lastIdx), key: key++ });
  }
  return parts;
}

export default function SupportMessage({ role, content, guides, attachments }) {
  const isUser = role === 'user';
  const parts = isUser
    ? [{ type: 'md', text: content, key: 0 }]
    : renderWithGuides(content, guides || []);

  return (
    <div className={`support-msg ${isUser ? 'user' : 'assistant'}`}>
      {parts.map(p =>
        p.type === 'guide' ? (
          <GuideCard key={p.key} guide={p.guide} />
        ) : (
          <div key={p.key} className="support-msg-body markdown-content">
            <ReactMarkdown>{p.text}</ReactMarkdown>
          </div>
        )
      )}
      {!!attachments?.length && (
        <div className="support-msg-attachments">
          {attachments.length} attachment{attachments.length > 1 ? 's' : ''}
        </div>
      )}
    </div>
  );
}

function GuideCard({ guide }) {
  const apiBase = import.meta.env.VITE_API_URL || 'http://localhost:8001';
  const imgSrc = guide.screenshot ? `${apiBase}/static/support/${guide.screenshot}` : null;
  return (
    <div className="support-guide">
      <div className="support-guide-title">{guide.title}</div>
      {imgSrc && (
        <img
          className="support-guide-img"
          src={imgSrc}
          alt={guide.title}
          onError={(e) => { e.currentTarget.style.display = 'none'; }}
        />
      )}
      <ol className="support-guide-steps">
        {(guide.steps || []).map((step, i) => <li key={i}>{step}</li>)}
      </ol>
    </div>
  );
}
