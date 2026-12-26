import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import {
  CONSENT_KEY, CONSENT_EVENT, getConsent, setConsent, dntActive, analyticsAllowed,
  identifyPayload,
} from './consent';

describe('consent storage', () => {
  beforeEach(() => { localStorage.clear(); });

  it('returns null when nothing has been chosen', () => {
    expect(getConsent()).toBe(null);
  });

  it('round-trips granted and denied', () => {
    setConsent('granted');
    expect(localStorage.getItem(CONSENT_KEY)).toBe('granted');
    expect(getConsent()).toBe('granted');
    setConsent('denied');
    expect(getConsent()).toBe('denied');
  });

  it('ignores unknown values, in storage and via setConsent', () => {
    setConsent('maybe');
    expect(getConsent()).toBe(null);
    localStorage.setItem(CONSENT_KEY, 'garbage');
    expect(getConsent()).toBe(null);
  });

  it('dispatches a window event on change', () => {
    const seen = [];
    const handler = (e) => seen.push(e.detail);
    window.addEventListener(CONSENT_EVENT, handler);
    setConsent('granted');
    window.removeEventListener(CONSENT_EVENT, handler);
    expect(seen).toEqual(['granted']);
  });

  it('tolerates localStorage throwing', () => {
    const get = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('blocked'); });
    const set = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('blocked'); });
    expect(getConsent()).toBe(null);
    expect(() => setConsent('granted')).not.toThrow();
    get.mockRestore();
    set.mockRestore();
  });
});

describe('dntActive', () => {
  afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); });

  it('is false with no signal', () => {
    vi.stubGlobal('navigator', { doNotTrack: null });
    expect(dntActive()).toBe(false);
  });

  it('detects navigator.doNotTrack', () => {
    vi.stubGlobal('navigator', { doNotTrack: '1' });
    expect(dntActive()).toBe(true);
  });

  it('detects window.doNotTrack', () => {
    vi.stubGlobal('navigator', { doNotTrack: null });
    window.doNotTrack = '1';
    expect(dntActive()).toBe(true);
    delete window.doNotTrack;
  });

  it('detects globalPrivacyControl', () => {
    vi.stubGlobal('navigator', { globalPrivacyControl: true });
    expect(dntActive()).toBe(true);
  });

  it('blocks analytics even when consent was granted', () => {
    setConsent('granted');
    vi.stubGlobal('navigator', { doNotTrack: '1' });
    expect(analyticsAllowed()).toBe(false);
  });

  it('allows analytics with consent and no signal', () => {
    setConsent('granted');
    vi.stubGlobal('navigator', { doNotTrack: null });
    expect(analyticsAllowed()).toBe(true);
  });
});

describe('telemetry identity', () => {
  it('is id-only — no email or display name', () => {
    const payload = identifyPayload({ id: 'u_1', email: 'a@b.com', display_name: 'A' });
    expect(payload).toEqual({ id: 'u_1' });
    expect(identifyPayload(null)).toBe(null);
  });
});
