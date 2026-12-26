import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import ConsentBanner from './ConsentBanner';
import { CONSENT_KEY, CONSENT_EVENT } from '../consent';

const ACCEPT = /accept/i;

describe('ConsentBanner', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.stubEnv('VITE_POSTHOG_KEY', 'phc_test');
    vi.stubGlobal('navigator', { doNotTrack: null });
  });
  afterEach(() => { vi.unstubAllEnvs(); vi.unstubAllGlobals(); });

  it('renders when a key is set and consent is unset', () => {
    render(<ConsentBanner />);
    expect(screen.getByRole('button', { name: ACCEPT })).toBeInTheDocument();
  });

  it('does not render without an analytics key', () => {
    vi.stubEnv('VITE_POSTHOG_KEY', '');
    const { container } = render(<ConsentBanner />);
    expect(container).toBeEmptyDOMElement();
  });

  it('does not render once a choice was made', () => {
    localStorage.setItem(CONSENT_KEY, 'denied');
    const { container } = render(<ConsentBanner />);
    expect(container).toBeEmptyDOMElement();
  });

  it('does not render when DNT is active', () => {
    vi.stubGlobal('navigator', { doNotTrack: '1' });
    const { container } = render(<ConsentBanner />);
    expect(container).toBeEmptyDOMElement();
  });

  it('Accept persists granted, fires the event and hides the banner', () => {
    const seen = [];
    const handler = (e) => seen.push(e.detail);
    window.addEventListener(CONSENT_EVENT, handler);
    const { container } = render(<ConsentBanner />);
    fireEvent.click(screen.getByRole('button', { name: ACCEPT }));
    window.removeEventListener(CONSENT_EVENT, handler);
    expect(localStorage.getItem(CONSENT_KEY)).toBe('granted');
    expect(seen).toEqual(['granted']);
    expect(container).toBeEmptyDOMElement();
  });

  it('Decline persists denied and hides the banner', () => {
    const { container } = render(<ConsentBanner />);
    fireEvent.click(screen.getByRole('button', { name: /decline/i }));
    expect(localStorage.getItem(CONSENT_KEY)).toBe('denied');
    expect(container).toBeEmptyDOMElement();
  });
});
