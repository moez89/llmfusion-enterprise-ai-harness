import { useState } from 'react';
import './ModelPicker.css';

export default function ModelPicker({ models, selected, onToggle, maxReached = false, mode = 'multi', excluded = [], excludedReason = 'Unavailable' }) {
  const [search, setSearch] = useState('');

  const excludedSet = new Set(excluded);
  const filtered = models.filter(m =>
    m.name.toLowerCase().includes(search.toLowerCase()) ||
    m.id.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="model-picker">
      <div className="picker-search">
        <input
          data-testid="model-picker-search-input"
          className="picker-search-input"
          placeholder="Search models…"
          value={search}
          onChange={e => setSearch(e.target.value)}
        />
      </div>

      <div className="picker-list">
        {filtered.length === 0 && (
          <div className="picker-empty">No models match "{search}"</div>
        )}
        {filtered.map(model => {
          const isSelected = selected.includes(model.id);
          const isExcluded = excludedSet.has(model.id);
          const isDisabled = isExcluded || (mode === 'multi' && maxReached && !isSelected);

          return (
            <div
              key={model.id}
              data-testid="model-picker-item"
              className={`picker-item ${isSelected ? 'selected' : ''} ${isDisabled ? 'disabled' : ''}`}
              onClick={() => !isDisabled && onToggle(model.id)}
              title={isExcluded ? excludedReason : undefined}
            >
              <div className="picker-item-check">
                {isSelected ? '✓' : mode === 'single' ? '○' : '+'}
              </div>
              <div className="picker-item-info">
                <span className="picker-item-name">{model.name}</span>
                <span className="picker-item-id">{model.id}</span>
              </div>
              {isExcluded && (
                <span className="picker-item-excluded">{excludedReason}</span>
              )}
              {!isExcluded && model.context_length && (
                <span className="picker-item-ctx">
                  {model.context_length >= 1000000
                    ? `${(model.context_length / 1000000).toFixed(0)}M`
                    : `${Math.round(model.context_length / 1000)}K`}
                </span>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
