import { useState, useEffect } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { api } from '../api';
import ModelPicker from '../components/council/ModelPicker';
import './CouncilBuilderPage.css';

export default function CouncilBuilderPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const isEdit = Boolean(id);

  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [members, setMembers] = useState([]);
  const [chairman, setChairman] = useState('');
  const [availableModels, setAvailableModels] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [tab, setTab] = useState('members'); // 'members' | 'chairman'

  useEffect(() => {
    const load = async () => {
      try {
        const [modelsData] = await Promise.all([api.getAvailableModels()]);
        setAvailableModels(modelsData.models || []);

        if (isEdit) {
          const council = await api.getCouncil(id);
          // Built-in councils are read-only. Redirect to the councils list
          // (where Duplicate is the only edit-like action available).
          if (council.is_template) {
            navigate('/app/councils', { replace: true });
            return;
          }
          setName(council.name);
          setDescription(council.description || '');
          setMembers(council.member_models);
          setChairman(council.chairman_model);
        }
      } catch (e) {
        setError(e.message);
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [id, isEdit, navigate]);

  const toggleMember = (modelId) => {
    setMembers(prev =>
      prev.includes(modelId)
        ? prev.filter(m => m !== modelId)
        : prev.length >= 12 ? prev : [...prev, modelId]
    );
  };

  const handleSave = async () => {
    setError('');
    if (!name.trim()) { setError('Council name is required'); return; }
    if (members.length === 0) { setError('Add at least one council member'); return; }
    if (!chairman) { setError('Select a chairman model'); return; }
    if (members.includes(chairman)) { setError('Chairman cannot also be a council member'); return; }

    setSaving(true);
    try {
      const payload = { name: name.trim(), description: description.trim() || null, member_models: members, chairman_model: chairman };
      if (isEdit) {
        await api.updateCouncil(id, payload);
      } else {
        await api.createCouncil(payload);
      }
      navigate('/app/councils');
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <div className="builder-loading">Loading models…</div>;

  return (
    <div className="builder-page">
      <div className="builder-header">
        <button data-testid="council-builder-back" className="back-btn" onClick={() => navigate('/app/councils')}>← Back</button>
        <h2>{isEdit ? 'Edit Council' : 'New Council'}</h2>
      </div>

      {error && <div className="builder-error">{error}</div>}

      <div className="builder-body">
        {/* Left: form fields */}
        <div className="builder-form">
          <label className="form-label">Council Name</label>
          <input
            data-testid="council-builder-name-input"
            className="form-input"
            value={name}
            onChange={e => setName(e.target.value)}
            placeholder="e.g. My Reasoning Council"
            maxLength={100}
          />

          <label className="form-label">Description (optional)</label>
          <textarea
            data-testid="council-builder-description-input"
            className="form-input form-textarea"
            value={description}
            onChange={e => setDescription(e.target.value)}
            placeholder="What is this council best used for?"
            rows={3}
          />

          <div className="selection-summary">
            <div className="summary-item">
              <span className="summary-label">Members</span>
              <span className={`summary-count ${members.length === 12 ? 'max' : ''}`}>
                {members.length}/12
              </span>
            </div>
            <div className="summary-item">
              <span className="summary-label">Chairman</span>
              <span className="summary-chairman">
                {chairman ? chairman.split('/').pop() : <em>not set</em>}
              </span>
            </div>
          </div>

          {members.length > 0 && (
            <div className="selected-chips">
              {members.map(m => (
                <span key={m} data-testid="council-builder-selected-chip" className="selected-chip" onClick={() => toggleMember(m)}>
                  {m.split('/').pop()} ✕
                </span>
              ))}
            </div>
          )}

          <button data-testid="council-builder-save" className="save-btn" onClick={handleSave} disabled={saving}>
            {saving ? 'Saving…' : isEdit ? 'Save Changes' : 'Create Council'}
          </button>
        </div>

        {/* Right: model picker */}
        <div className="builder-picker">
          <div className="picker-tabs">
            <button data-testid="council-builder-tab-members" className={`picker-tab ${tab === 'members' ? 'active' : ''}`} onClick={() => setTab('members')}>
              Council Members {members.length > 0 && `(${members.length})`}
            </button>
            <button data-testid="council-builder-tab-chairman" className={`picker-tab ${tab === 'chairman' ? 'active' : ''}`} onClick={() => setTab('chairman')}>
              Chairman {chairman && '✓'}
            </button>
          </div>

          {tab === 'members' ? (
            <ModelPicker
              models={availableModels}
              selected={members}
              onToggle={toggleMember}
              maxReached={members.length >= 12}
              mode="multi"
              excluded={chairman ? [chairman] : []}
              excludedReason="Chairman"
            />
          ) : (
            <ModelPicker
              models={availableModels}
              selected={chairman ? [chairman] : []}
              onToggle={(modelId) => setChairman(modelId === chairman ? '' : modelId)}
              mode="single"
              excluded={members}
              excludedReason="Member"
            />
          )}
        </div>
      </div>
    </div>
  );
}
