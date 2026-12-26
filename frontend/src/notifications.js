/**
 * Browser (in-tab) notification helpers.
 *
 * Web Notifications fire only while an LLM Fusion tab is still open somewhere —
 * even if it's backgrounded or another tab is focused. They do NOT fire when the
 * browser/tab is fully closed; that would require a service worker + Web Push,
 * which is intentionally out of scope. The "resume after tab close" flow (the
 * answer keeps generating server-side and is shown on return) covers that case.
 */

const PREF_KEY = 'lc_notify_when_ready';

export function notificationsSupported() {
  return typeof window !== 'undefined' && 'Notification' in window;
}

export function notificationPermission() {
  return notificationsSupported() ? Notification.permission : 'denied';
}

export async function requestNotificationPermission() {
  if (!notificationsSupported()) return 'denied';
  try {
    return await Notification.requestPermission();
  } catch {
    return 'denied';
  }
}

export function notifyPref() {
  try {
    return localStorage.getItem(PREF_KEY) === '1';
  } catch {
    return false;
  }
}

export function setNotifyPref(on) {
  try {
    localStorage.setItem(PREF_KEY, on ? '1' : '0');
  } catch {
    /* storage unavailable (private mode) — feature simply won't persist */
  }
}

/**
 * Fire the "answer ready" notification, but only if the user opted in, granted
 * permission, and the tab isn't currently focused (no point interrupting them
 * when they're already looking at the result).
 */
export function fireReadyNotification(bodyText) {
  if (!notifyPref()) return;
  if (!notificationsSupported() || Notification.permission !== 'granted') return;
  if (!document.hidden) return;
  try {
    const n = new Notification('Your council answer is ready', {
      body: bodyText || 'The council has finished deliberating.',
      tag: 'lc-council-ready',
    });
    n.onclick = () => {
      window.focus();
      n.close();
    };
  } catch {
    /* notification construction can throw on some platforms — ignore */
  }
}
