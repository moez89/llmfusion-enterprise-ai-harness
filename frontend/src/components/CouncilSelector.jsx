import BrandMark from './BrandMark';
import './CouncilSelector.css';

/* Provider-ish accent color keyed off the council name's first word. */
const PROVIDER_COLORS = {
  anthropic: '#d97757', openai: '#6a9bcc', google: '#c9a227',
  'x-ai': '#c0ff00', xai: '#c0ff00', mistralai: '#b0aea5',
  deepseek: '#6a9bcc', meta: '#b0aea5', qwen: '#c9a227', perplexity: '#6a9bcc',
};
function dotColor(name = '') {
  const key = name.toLowerCase().split(/[\s/-]/)[0];
  return PROVIDER_COLORS[key] || '#d97757';
}

/* "anthropic/claude-opus-4.7" → "Opus 4.7"; "openai/gpt-5.1" → "GPT 5.1". */
function chairmanShortName(modelId = '') {
  const tail = (modelId.split('/').pop() || modelId)
    .replace(/^claude-/, '')
    .replace(/-(preview|latest|exp|beta)$/, '');
  return tail
    .split('-')
    .map(part => /^gpt$/i.test(part) ? 'GPT' : part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ');
}

/*
 * Council selector shown above the composer.
 * - Expanded (fresh chat): a swipeable scroll-snap carousel of councils.
 * - Collapsed (generating, or viewing a saved conversation): a slim bar with the
 *   active/used council and the orbiting brand mark.
 */
export default function CouncilSelector({
  councils = [],
  activeCouncilId,
  onSelect,
  collapsed = false,
  working = false,
  councilName = null,
}) {
  if (collapsed) {
    const active = councils.find(c => c.id === activeCouncilId);
    const label = councilName || active?.name || 'Default council';
    return (
      <div className="cs-collapsed">
        <BrandMark size={22} animated={working ? true : 'idle'} />
        <span className="cs-collapsed-label">
          <strong>{label}</strong> is active
        </span>
      </div>
    );
  }

  if (councils.length === 0) {
    return (
      <div className="cs-expanded">
        <div className="cs-empty">No councils yet — create one to get started.</div>
      </div>
    );
  }

  return (
    <div className="cs-expanded">
      <div className="cs-hint">Swipe to choose a council</div>
      <div className="cs-track" role="listbox" aria-label="Select a council">
        {councils.map(c => {
          const isActive = c.id === activeCouncilId;
          return (
            <button
              key={c.id}
              data-testid="council-selector-card"
              role="option"
              aria-selected={isActive}
              className={`cs-card ${isActive ? 'active' : ''}`}
              onClick={() => onSelect?.(c.id)}
              style={{ '--cs-accent': dotColor(c.name) }}
            >
              <div className="cs-card-mark">
                {isActive ? (
                  <BrandMark size={44} animated />
                ) : (
                  <span className="cs-card-dot" />
                )}
              </div>
              <div className="cs-card-name">{c.name}</div>
              <div className="cs-card-meta">
                {c.chairman_model
                  ? `${chairmanShortName(c.chairman_model)} Chairman`
                  : 'Council'}
                {' & '}
                {(c.member_models?.length ?? 0)} Members
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
