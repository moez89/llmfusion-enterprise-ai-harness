import './CouncilProgress.css';

const shortName = (id) => (id?.includes('/') ? id.split('/')[1] : id) || id;

/**
 * Live per-council-member status for a stage in progress.
 *
 * `models`   – expected council members (so pending ones show before they reply)
 * `progress` – { [modelId]: 'done' | 'failed' } as responses land
 * `active`   – whether this stage is currently running (drives the pulse)
 *
 * States: thinking (animated dot) → received (check) / failed (×). Members not
 * yet in `progress` while `active` show as "thinking"; any extra models that
 * reply but weren't in the expected list are appended defensively.
 */
export default function CouncilProgress({ models = [], progress = {}, active = false, label }) {
  const roster = [...models];
  for (const m of Object.keys(progress)) {
    if (!roster.includes(m)) roster.push(m);
  }
  if (roster.length === 0) return null;

  const doneCount = roster.filter((m) => progress[m] === 'done').length;

  return (
    <div className="council-progress" role="status" aria-live="polite">
      <div className="council-progress-head">
        <span className="council-progress-label">{label}</span>
        <span className="council-progress-count">{doneCount}/{roster.length} responded</span>
      </div>
      <ul className="council-progress-list">
        {roster.map((m) => {
          const state = progress[m] || (active ? 'thinking' : 'queued');
          return (
            <li key={m} className={`cp-member cp-${state}`} title={m}>
              <span className="cp-status-dot" aria-hidden="true" />
              <span className="cp-member-name">{shortName(m)}</span>
              <span className="cp-state-text">
                {state === 'done' && 'received'}
                {state === 'failed' && 'no response'}
                {state === 'thinking' && 'thinking…'}
                {state === 'queued' && 'queued'}
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
