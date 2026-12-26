import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api';
import { useAuth } from '../contexts/AuthContext';
import CouncilCard from '../components/council/CouncilCard';
import './CouncilsPage.css';

export default function CouncilsPage() {
  const navigate = useNavigate();
  const { user, refreshUser } = useAuth();
  const [councils, setCouncils] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [busyId, setBusyId] = useState(null);
  const [showArchived, setShowArchived] = useState(false);

  useEffect(() => { load(); }, [showArchived]);

  const load = async () => {
    try {
      const data = await api.listCouncils({ includeArchived: true });
      setCouncils(data);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (id) => {
    if (!confirm('Delete this council? This cannot be undone.')) return;
    try {
      await api.deleteCouncil(id);
      setCouncils(prev => prev.filter(c => c.id !== id));
    } catch (e) {
      alert(e.message);
    }
  };

  const handleArchive = async (id) => {
    try {
      await api.archiveCouncil(id);
      setCouncils(prev => prev.map(c => c.id === id ? { ...c, is_archived: true } : c));
      // If we archived the default council, AuthContext is now stale.
      if (user?.default_council_id === id) await refreshUser();
    } catch (e) {
      alert(e.message);
    }
  };

  const handleUnarchive = async (id) => {
    try {
      await api.unarchiveCouncil(id);
      setCouncils(prev => prev.map(c => c.id === id ? { ...c, is_archived: false } : c));
    } catch (e) {
      alert(e.message);
    }
  };

  const handleDuplicate = async (id) => {
    try {
      const copy = await api.duplicateCouncil(id);
      navigate(`/app/councils/${copy.id}/edit`);
    } catch (e) {
      alert(e.message);
    }
  };

  const handleUse = async (id) => {
    setBusyId(id);
    try {
      await api.setDefaultCouncil(id);
      await refreshUser();
      navigate('/app/chat', { state: { councilId: id } });
    } catch (e) {
      alert(e.message);
    } finally {
      setBusyId(null);
    }
  };

  // Active (non-archived) sections.
  const myCouncils = councils.filter(c => !c.is_template && !c.is_archived);
  const templates = councils.filter(c => c.is_template && !c.is_archived);
  const archived = councils.filter(c => c.is_archived);

  // Picker invariant: at least one council must be visible (matches backend).
  const visibleCount = myCouncils.length + templates.length;

  return (
    <div className="councils-page">
      <div className="councils-header">
        <div>
          <h2>My Councils</h2>
          <p>Build custom councils of up to 12 models + 1 chairman. Built-in councils can be duplicated to customize.</p>
        </div>
        <button data-testid="councils-new-council" className="create-btn" onClick={() => navigate('/app/councils/new')}>
          + New Council
        </button>
      </div>

      {error && <div className="councils-error">{error}</div>}

      {loading ? (
        <div className="councils-loading">Loading…</div>
      ) : (
        <>
          {myCouncils.length === 0 ? (
            <div className="councils-empty">
              <p>You haven't created any councils yet.</p>
              <p>Start from scratch or duplicate one of the built-in councils below.</p>
            </div>
          ) : (
            <div className="councils-grid">
              {myCouncils.map(c => (
                <CouncilCard
                  key={c.id}
                  council={c}
                  isDefault={user?.default_council_id === c.id}
                  onEdit={() => navigate(`/app/councils/${c.id}/edit`)}
                  onDelete={visibleCount > 1 ? () => handleDelete(c.id) : undefined}
                  onArchive={visibleCount > 1 ? () => handleArchive(c.id) : undefined}
                  onDuplicate={() => handleDuplicate(c.id)}
                  onUse={() => handleUse(c.id)}
                  useDisabled={busyId === c.id}
                />
              ))}
            </div>
          )}

          <h3 className="templates-heading">Built-in</h3>
          <div className="councils-grid">
            {templates.map(c => (
              <CouncilCard
                key={c.id}
                council={c}
                isDefault={user?.default_council_id === c.id}
                onDuplicate={() => handleDuplicate(c.id)}
                onArchive={visibleCount > 1 ? () => handleArchive(c.id) : undefined}
                onUse={() => handleUse(c.id)}
                useDisabled={busyId === c.id}
              />
            ))}
          </div>

          {archived.length > 0 && (
            <>
              <button
                data-testid="councils-archived-toggle"
                className="archived-toggle"
                onClick={() => setShowArchived(v => !v)}
              >
                {showArchived ? '▾' : '▸'} Archived ({archived.length})
              </button>
              {showArchived && (
                <div className="councils-grid">
                  {archived.map(c => (
                    <CouncilCard
                      key={c.id}
                      council={c}
                      onUnarchive={() => handleUnarchive(c.id)}
                      onDelete={!c.is_template ? () => handleDelete(c.id) : undefined}
                    />
                  ))}
                </div>
              )}
            </>
          )}
        </>
      )}
    </div>
  );
}
