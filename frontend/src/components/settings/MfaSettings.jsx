import { useState, useEffect } from 'react';
import { api } from '../../api';
import { useAuth } from '../../contexts/AuthContext';
import './MfaSettings.css';

export default function MfaSettings() {
  const { refreshUser } = useAuth();
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [setupData, setSetupData] = useState(null);
  const [setupCode, setSetupCode] = useState('');
  const [verifying, setVerifying] = useState(false);
  const [backupCodes, setBackupCodes] = useState(null);
  const [copiedSecret, setCopiedSecret] = useState(false);
  const [copiedBackup, setCopiedBackup] = useState(false);

  const [disabling, setDisabling] = useState(false);
  const [showDisable, setShowDisable] = useState(false);
  const [disableCode, setDisableCode] = useState('');

  const loadStatus = async () => {
    try {
      setStatus(await api.mfaStatus());
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { loadStatus(); }, []);

  const handleSetup = async () => {
    setError('');
    setLoading(true);
    try {
      const data = await api.mfaSetup();
      setSetupData(data);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleVerifySetup = async (e) => {
    e.preventDefault();
    setError('');
    setVerifying(true);
    try {
      const res = await api.mfaVerifySetup(setupCode);
      setBackupCodes(res.backup_codes);
      setSetupData(null);
      setSetupCode('');
      await loadStatus();
      await refreshUser();
    } catch (e) {
      setError(e.message);
    } finally {
      setVerifying(false);
    }
  };

  const handleDisable = async (e) => {
    e.preventDefault();
    setError('');
    setDisabling(true);
    try {
      await api.mfaDisable(disableCode);
      setShowDisable(false);
      setDisableCode('');
      setBackupCodes(null);
      await loadStatus();
      await refreshUser();
    } catch (e) {
      setError(e.message);
    } finally {
      setDisabling(false);
    }
  };

  const copySecret = () => {
    if (!setupData) return;
    navigator.clipboard.writeText(setupData.secret);
    setCopiedSecret(true);
    setTimeout(() => setCopiedSecret(false), 2000);
  };

  const copyBackupCodes = () => {
    if (!backupCodes) return;
    navigator.clipboard.writeText(backupCodes.join('\n'));
    setCopiedBackup(true);
    setTimeout(() => setCopiedBackup(false), 2000);
  };

  if (loading && !setupData) {
    return (
      <div className="mfa-settings">
        <h3>Security</h3>
        <p className="mfa-desc">Loading...</p>
      </div>
    );
  }

  if (backupCodes) {
    return (
      <div className="mfa-settings">
        <h3>Security</h3>
        <div className="mfa-backup-banner">
          <div className="mfa-backup-title">Save your backup codes</div>
          <p className="mfa-backup-warning">
            Store these codes somewhere safe. Each code can only be used once, and they will not be shown again.
          </p>
          <div className="mfa-backup-grid">
            {backupCodes.map((code, i) => (
              <code key={i} className="mfa-backup-code">{code}</code>
            ))}
          </div>
          <div className="mfa-backup-actions">
            <button data-testid="settings-mfa-backup-copy" className="mfa-copy-btn" onClick={copyBackupCodes}>
              {copiedBackup ? 'Copied!' : 'Copy all'}
            </button>
            <button data-testid="settings-mfa-backup-done" className="mfa-done-btn" onClick={() => setBackupCodes(null)}>Done</button>
          </div>
        </div>
      </div>
    );
  }

  if (setupData) {
    return (
      <div className="mfa-settings">
        <h3>Security</h3>
        {error && <div className="mfa-error">{error}</div>}
        <div className="mfa-setup-flow">
          <p className="mfa-step">1. Scan this QR code with your authenticator app</p>
          <div className="mfa-qr-container">
            <img src={setupData.qr_data_uri} alt="MFA QR Code" className="mfa-qr" />
          </div>
          <p className="mfa-step">Or enter this key manually:</p>
          <div className="mfa-secret-row">
            <code className="mfa-secret">{setupData.secret}</code>
            <button data-testid="settings-mfa-secret-copy" className="mfa-copy-btn" onClick={copySecret}>
              {copiedSecret ? 'Copied!' : 'Copy'}
            </button>
          </div>
          <p className="mfa-step">2. Enter the 6-digit code from your app to verify</p>
          <form className="mfa-verify-form" onSubmit={handleVerifySetup}>
            <input
              data-testid="settings-mfa-setup-code-input"
              type="text"
              className="mfa-code-input"
              value={setupCode}
              onChange={e => setSetupCode(e.target.value)}
              placeholder="000000"
              maxLength={6}
              autoComplete="one-time-code"
              autoFocus
            />
            <button data-testid="settings-mfa-verify" className="mfa-verify-btn" type="submit" disabled={verifying || setupCode.length < 6}>
              {verifying ? 'Verifying...' : 'Verify & enable'}
            </button>
          </form>
          <button data-testid="settings-mfa-setup-cancel" className="mfa-cancel-btn" onClick={() => { setSetupData(null); setSetupCode(''); setError(''); }}>
            Cancel
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="mfa-settings">
      <h3>Security</h3>
      {error && <div className="mfa-error">{error}</div>}

      {status?.mfa_enabled ? (
        <div className="mfa-enabled-section">
          <div className="mfa-status-row">
            <span className="mfa-status-badge enabled">Enabled</span>
            <span className="mfa-status-text">Two-factor authentication is active</span>
          </div>
          <p className="mfa-desc">
            {status.backup_codes_remaining} backup code{status.backup_codes_remaining !== 1 ? 's' : ''} remaining
          </p>
          {showDisable ? (
            <form className="mfa-disable-form" onSubmit={handleDisable}>
              <label className="mfa-disable-label">Enter a code to disable MFA</label>
              <div className="mfa-disable-row">
                <input
                  data-testid="settings-mfa-disable-code-input"
                  type="text"
                  className="mfa-code-input"
                  value={disableCode}
                  onChange={e => setDisableCode(e.target.value)}
                  placeholder="Code or backup code"
                  maxLength={9}
                  autoFocus
                />
                <button data-testid="settings-mfa-disable-confirm" className="mfa-disable-confirm-btn" type="submit" disabled={disabling || !disableCode}>
                  {disabling ? 'Disabling...' : 'Confirm disable'}
                </button>
                <button data-testid="settings-mfa-disable-cancel" type="button" className="mfa-cancel-btn" onClick={() => { setShowDisable(false); setDisableCode(''); setError(''); }}>
                  Cancel
                </button>
              </div>
            </form>
          ) : (
            <button data-testid="settings-mfa-disable" className="mfa-disable-btn" onClick={() => setShowDisable(true)}>
              Disable two-factor authentication
            </button>
          )}
        </div>
      ) : (
        <div className="mfa-disabled-section">
          <p className="mfa-desc">
            Add an extra layer of security to your account. Two-factor authentication requires a code from
            your authenticator app each time you sign in, protecting your account and payment methods.
          </p>
          <button data-testid="settings-mfa-enable" className="mfa-enable-btn" onClick={handleSetup}>
            Enable two-factor authentication
          </button>
        </div>
      )}
    </div>
  );
}
