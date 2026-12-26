import { useState, useEffect } from 'react';
import { Navigate } from 'react-router-dom';
import { api } from '../api';
import './AdminUpdatesPage.css';

export default function AdminUpdatesPage() {
  const [adminCheck, setAdminCheck] = useState({ loading: true, isAdmin: false });
  const [drafts, setDrafts] = useState([]);
  const [sends, setSends] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [busyId, setBusyId] = useState(null);

  useEffect(() => {
    api.isAdmin()
      .then(r => setAdminCheck({ loading: false, isAdmin: !!r.is_admin }))
      .catch(() => setAdminCheck({ loading: false, isAdmin: false }));
  }, []);

  useEffect(() => {
    if (!adminCheck.isAdmin) return;
    refresh();
  }, [adminCheck.isAdmin]);

  const refresh = async () => {
    setLoading(true);
    setError('');
    try {
      const [d, s] = await Promise.all([api.listUpdateDrafts(), api.listUpdateSends()]);
      setDrafts(d);
      setSends(s);
    } catch (e) {
      setError(e.message || 'Failed to load');
    } finally {
      setLoading(false);
    }
  };

  const handleSend = async (campaign) => {
    const ok = confirm(
      `Send "${campaign.name || campaign.id}" now?\n\n` +
      `This dispatches the campaign in Klaviyo to its full configured audience.`
    );
    if (!ok) return;
    setBusyId(campaign.id);
    try {
      await api.sendUpdateDraft(campaign.id);
      await refresh();
    } catch (e) {
      alert(e.message || 'Send failed');
    } finally {
      setBusyId(null);
    }
  };

  if (adminCheck.loading) return <div className="admin-updates-page">Checking access…</div>;
  if (!adminCheck.isAdmin) return <Navigate to="/app/chat" replace />;

  return (
    <div className="admin-updates-page">
      <div className="admin-updates-header">
        <div>
          <h2>Product updates</h2>
          <p>
            Drafts are authored in Klaviyo's campaign editor. Pick one below and send when
            it's ready — every send is logged.
          </p>
        </div>
        <button data-testid="admin-updates-refresh" className="refresh-btn" onClick={refresh} disabled={loading}>
          {loading ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>

      {error && <div className="admin-updates-error">{error}</div>}

      <section>
        <h3>Drafts in Klaviyo</h3>
        {drafts.length === 0 ? (
          <div className="admin-updates-empty">
            No draft campaigns. Create one in Klaviyo → Campaigns → New, save as Draft,
            then refresh.
          </div>
        ) : (
          <table className="admin-updates-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Created</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {drafts.map(d => (
                <tr key={d.id}>
                  <td>{d.name || <em>(untitled)</em>}</td>
                  <td>{d.created_at ? new Date(d.created_at).toLocaleString() : '—'}</td>
                  <td>
                    <button
                      data-testid="admin-updates-send"
                      className="send-btn"
                      disabled={busyId === d.id}
                      onClick={() => handleSend(d)}
                    >
                      {busyId === d.id ? 'Sending…' : 'Send now'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <section>
        <h3>Recent sends</h3>
        {sends.length === 0 ? (
          <div className="admin-updates-empty">No campaigns sent yet.</div>
        ) : (
          <table className="admin-updates-table">
            <thead>
              <tr>
                <th>Campaign</th>
                <th>Sent by</th>
                <th>Sent at</th>
              </tr>
            </thead>
            <tbody>
              {sends.map(s => (
                <tr key={s.id}>
                  <td>{s.campaign_name || s.campaign_id}</td>
                  <td>{s.sent_by_email || '—'}</td>
                  <td>{new Date(s.sent_at).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </div>
  );
}
