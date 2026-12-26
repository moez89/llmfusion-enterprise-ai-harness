import { useState, useEffect } from 'react';
import { api } from '../../api';
import './ApiKeyManager.css';

export default function ApiKeyManager() {
  const [keys, setKeys] = useState([]);
  const [newKeyName, setNewKeyName] = useState('');
  const [creating, setCreating] = useState(false);
  const [rawKey, setRawKey] = useState(null);   // shown once after creation
  const [copied, setCopied] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [editName, setEditName] = useState('');
  const [error, setError] = useState('');

  const load = async () => {
    try {
      setKeys(await api.listApiKeys());
    } catch (e) {
      setError(e.message);
    }
  };

  useEffect(() => { load(); }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    setCreating(true);
    setError('');
    try {
      const created = await api.createApiKey(newKeyName.trim() || 'Default');
      setRawKey(created.raw_key);
      setNewKeyName('');
      await load();
    } catch (e) {
      setError(e.message);
    } finally {
      setCreating(false);
    }
  };

  const handleRevoke = async (id) => {
    if (!confirm('Revoke this API key? Any integrations using it will stop working.')) return;
    try {
      await api.revokeApiKey(id);
      await load();
    } catch (e) {
      setError(e.message);
    }
  };

  const handleRename = async (id) => {
    if (!editName.trim()) return;
    try {
      await api.renameApiKey(id, editName.trim());
      setEditingId(null);
      await load();
    } catch (e) {
      setError(e.message);
    }
  };

  const handleCopy = () => {
    if (!rawKey) return;
    navigator.clipboard.writeText(rawKey);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const formatDate = (iso) => {
    if (!iso) return 'Never';
    return new Date(iso).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' });
  };

  return (
    <div className="api-key-manager">
      <h3>API Keys</h3>
      <p className="api-key-desc">
        Use API keys to authenticate requests to <code>POST /api/v1/query</code> or
        connect an MCP client to <code>/mcp/sse</code>.
        Keys start with <code>lc_</code> and are shown <strong>once</strong> on creation.
      </p>

      {error && <div className="ak-error">{error}</div>}

      {rawKey && (
        <div className="ak-new-key-banner">
          <div className="ak-new-key-label">New API key (copy it now — it won't be shown again)</div>
          <div className="ak-new-key-row">
            <code className="ak-raw-key">{rawKey}</code>
            <button data-testid="settings-apikey-copy" className="ak-copy-btn" onClick={handleCopy}>
              {copied ? 'Copied!' : 'Copy'}
            </button>
          </div>
          <button data-testid="settings-apikey-dismiss" className="ak-dismiss-btn" onClick={() => setRawKey(null)}>Done</button>
        </div>
      )}

      <form className="ak-create-form" onSubmit={handleCreate}>
        <input
          data-testid="settings-apikey-name-input"
          className="ak-name-input"
          type="text"
          placeholder="Key name (e.g. Claude Desktop)"
          value={newKeyName}
          onChange={e => setNewKeyName(e.target.value)}
          maxLength={100}
        />
        <button data-testid="settings-apikey-create" className="ak-create-btn" type="submit" disabled={creating}>
          {creating ? 'Creating…' : '+ Create key'}
        </button>
      </form>

      {keys.length === 0 ? (
        <p className="ak-empty">No API keys yet.</p>
      ) : (
        <div className="ak-table-scroll">
        <table className="ak-table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Prefix</th>
              <th>Created</th>
              <th>Last used</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {keys.map(k => (
              <tr key={k.id}>
                <td>
                  {editingId === k.id ? (
                    <span className="ak-edit-row">
                      <input
                        data-testid="settings-apikey-edit-input"
                        className="ak-edit-input"
                        value={editName}
                        onChange={e => setEditName(e.target.value)}
                        onKeyDown={e => e.key === 'Enter' && handleRename(k.id)}
                        autoFocus
                      />
                      <button data-testid="settings-apikey-rename-save" className="ak-save-btn" onClick={() => handleRename(k.id)}>Save</button>
                      <button data-testid="settings-apikey-rename-cancel" className="ak-cancel-btn" onClick={() => setEditingId(null)}>Cancel</button>
                    </span>
                  ) : (
                    <span
                      data-testid="settings-apikey-name-cell"
                      className="ak-name-cell"
                      onClick={() => { setEditingId(k.id); setEditName(k.name); }}
                      title="Click to rename"
                    >
                      {k.name}
                    </span>
                  )}
                </td>
                <td><code className="ak-prefix">{k.key_prefix}…</code></td>
                <td className="ak-date">{formatDate(k.created_at)}</td>
                <td className="ak-date">{formatDate(k.last_used_at)}</td>
                <td>
                  <button data-testid="settings-apikey-revoke" className="ak-revoke-btn" onClick={() => handleRevoke(k.id)}>Revoke</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      )}

      <div className="ak-docs">
        <h4>Usage</h4>
        <p>REST API:</p>
        <pre>{`curl -X POST https://<domain>/api/v1/query \\
  -H "Authorization: Bearer lc_YOUR_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"question": "What is quantum entanglement?"}'`}</pre>
        <p>MCP (Claude Desktop / any MCP client):</p>
        <pre>{`{
  "mcpServers": {
    "llm-fusion": {
      "url": "https://<domain>/mcp/sse",
      "headers": { "Authorization": "Bearer lc_YOUR_KEY" }
    }
  }
}`}</pre>
      </div>
    </div>
  );
}
