import { useState } from 'react';
import { useAuth } from '../../contexts/AuthContext';
import { api } from '../../api';

export default function PasswordSettings() {
  const { user } = useAuth();
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [confirm, setConfirm] = useState('');
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState('');

  if (user && user.has_password === false) {
    return (
      <>
        <h3>Password</h3>
        <p className="settings-helper">
          You signed in with a third-party provider, so there's no password to change on this account.
        </p>
      </>
    );
  }

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSaved(false);
    if (next !== confirm) {
      setError('New password and confirmation do not match.');
      return;
    }
    if (next.length < 8) {
      setError('New password must be at least 8 characters.');
      return;
    }
    setSaving(true);
    try {
      await api.changePassword(current, next);
      setCurrent('');
      setNext('');
      setConfirm('');
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    } catch (e) {
      setError(e.message || 'Could not update your password. Please try again.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <>
      <h3>Password</h3>
      <form className="settings-form" onSubmit={handleSubmit}>
        <div className="settings-field">
          <label htmlFor="settings-current-pw">Current password</label>
          <input
            data-testid="settings-password-current-input"
            id="settings-current-pw"
            type="password"
            className="settings-input"
            value={current}
            onChange={e => setCurrent(e.target.value)}
            autoComplete="current-password"
            required
          />
        </div>
        <div className="settings-field">
          <label htmlFor="settings-new-pw">New password</label>
          <input
            data-testid="settings-password-new-input"
            id="settings-new-pw"
            type="password"
            className="settings-input"
            value={next}
            onChange={e => setNext(e.target.value)}
            autoComplete="new-password"
            minLength={8}
            required
          />
        </div>
        <div className="settings-field">
          <label htmlFor="settings-confirm-pw">Confirm new password</label>
          <input
            data-testid="settings-password-confirm-input"
            id="settings-confirm-pw"
            type="password"
            className="settings-input"
            value={confirm}
            onChange={e => setConfirm(e.target.value)}
            autoComplete="new-password"
            minLength={8}
            required
          />
        </div>
        {error && <div className="settings-error">{error}</div>}
        <button data-testid="settings-password-submit" className="settings-save-btn" type="submit" disabled={saving}>
          {saving ? 'Updating…' : saved ? 'Password updated' : 'Change password'}
        </button>
      </form>
    </>
  );
}
