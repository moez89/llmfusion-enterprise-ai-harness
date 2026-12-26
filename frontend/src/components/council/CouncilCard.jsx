import './CouncilCard.css';

function shortName(modelId) {
  return modelId.split('/').pop().replace(/-/g, ' ');
}

export default function CouncilCard({
  council,
  onEdit,
  onDelete,
  onUse,
  onArchive,
  onUnarchive,
  onDuplicate,
  isDefault = false,
  useDisabled = false,
}) {
  const isArchived = council.is_archived === true;
  const isTemplate = council.is_template === true;

  return (
    <div className={`council-card ${isDefault ? 'default' : ''} ${isArchived ? 'archived' : ''}`}>
      <div className="council-card-header">
        <span className="council-card-name">{council.name}</span>
        {isDefault && <span className="default-badge">Default</span>}
        {isTemplate && <span className="template-badge">Built-in</span>}
        {isArchived && <span className="archived-badge">Archived</span>}
      </div>

      {council.description && (
        <p className="council-card-desc">{council.description}</p>
      )}

      <div className="council-card-models">
        <span className="models-label">{council.member_models.length} members · Chairman: </span>
        <span className="chairman-name">{shortName(council.chairman_model)}</span>
      </div>

      <div className="council-card-chips">
        {council.member_models.slice(0, 4).map(m => (
          <span key={m} className="model-chip">{shortName(m)}</span>
        ))}
        {council.member_models.length > 4 && (
          <span className="model-chip more">+{council.member_models.length - 4}</span>
        )}
      </div>

      <div className="council-card-actions">
        {!isArchived && (
          <button data-testid="council-card-use" className="card-btn primary" onClick={onUse} disabled={useDisabled}>
            {useDisabled ? 'Setting…' : isDefault ? 'In Use' : 'Use'}
          </button>
        )}
        {isArchived && onUnarchive && (
          <button data-testid="council-card-unarchive" className="card-btn primary" onClick={onUnarchive}>Unarchive</button>
        )}
        {!isArchived && isTemplate && onDuplicate && (
          <button data-testid="council-card-duplicate" className="card-btn" onClick={onDuplicate}>Duplicate</button>
        )}
        {!isArchived && !isTemplate && onEdit && (
          <button data-testid="council-card-edit" className="card-btn" onClick={onEdit}>Edit</button>
        )}
        {!isArchived && onArchive && (
          <button data-testid="council-card-archive" className="card-btn" onClick={onArchive}>Archive</button>
        )}
        {!isArchived && !isTemplate && onDelete && (
          <button data-testid="council-card-delete" className="card-btn danger" onClick={onDelete}>Delete</button>
        )}
      </div>
    </div>
  );
}
