import { useState } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { api } from '../api';
import MfaSettings from '../components/settings/MfaSettings';
import PasswordSettings from '../components/settings/PasswordSettings';
import './SettingsPage.css';

export default function SettingsPage() {
  const { user } = useAuth();
  const [displayName, setDisplayName] = useState(user?.display_name || '');
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState('');

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setSaved(false);
    setError('');
    try {
      await api.updateMe({ display_name: displayName.trim() || user?.email?.split('@')[0] || 'User' });
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    } catch (e) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="settings-page">
      <h2>Settings</h2>

      <section className="settings-section">
        <h3>Profile</h3>
        <form className="settings-form" onSubmit={handleSave}>
          <div className="settings-field">
            <label>Email</label>
            <input data-testid="settings-email-input" type="email" value={user?.email || ''} disabled className="settings-input disabled" />
          </div>
          <div className="settings-field">
            <label>Display name</label>
            <input
              data-testid="settings-display-name-input"
              type="text"
              value={displayName}
              onChange={e => setDisplayName(e.target.value)}
              placeholder="Your name"
              maxLength={100}
              className="settings-input"
            />
          </div>
          {error && <div className="settings-error">{error}</div>}
          <button data-testid="settings-save" className="settings-save-btn" type="submit" disabled={saving}>
            {saving ? 'Saving…' : saved ? 'Saved!' : 'Save changes'}
          </button>
        </form>
      </section>

      <section className="settings-section">
        <MfaSettings />
      </section>

      <section className="settings-section">
        <PasswordSettings />
      </section>
    </div>
  );
}
