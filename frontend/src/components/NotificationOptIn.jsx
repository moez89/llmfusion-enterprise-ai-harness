import { useState } from 'react';
import {
  notificationsSupported,
  notificationPermission,
  requestNotificationPermission,
  notifyPref,
  setNotifyPref,
} from '../notifications';
import './NotificationOptIn.css';

/**
 * "Enable notification once response is ready?" prompt, shown while the council
 * is deliberating. Asks for browser notification permission (must be triggered
 * by a user gesture) and remembers the choice. Once granted+enabled, or if the
 * browser blocked notifications, it collapses to a small status line.
 */
export default function NotificationOptIn() {
  const [perm, setPerm] = useState(notificationPermission());
  const [enabled, setEnabled] = useState(notifyPref());

  if (!notificationsSupported()) return null;

  const enable = async () => {
    let p = perm;
    if (p === 'default') {
      p = await requestNotificationPermission();
      setPerm(p);
    }
    if (p === 'granted') {
      setNotifyPref(true);
      setEnabled(true);
    }
  };

  const disable = () => {
    setNotifyPref(false);
    setEnabled(false);
  };

  if (perm === 'denied') {
    return (
      <div className="notify-optin notify-optin-muted">
        Notifications are blocked in your browser. You can safely leave this tab —
        your answer will be here when you return.
      </div>
    );
  }

  if (enabled && perm === 'granted') {
    return (
      <div className="notify-optin notify-optin-on">
        🔔 We&apos;ll notify you when the answer is ready. You can switch tabs.{' '}
        <button type="button" data-testid="notif-disable" className="notify-optin-link" onClick={disable}>
          Turn off
        </button>
      </div>
    );
  }

  return (
    <div className="notify-optin">
      <span>Taking a moment — enable a notification once the response is ready?</span>
      <button type="button" data-testid="notif-enable" className="notify-optin-btn" onClick={enable}>
        Notify me when ready
      </button>
    </div>
  );
}
