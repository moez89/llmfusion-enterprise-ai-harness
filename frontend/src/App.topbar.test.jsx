import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { DashboardTopbar } from './App.jsx';

// The topbar title is derived from a crumbs map keyed by pathname prefix.
// These cases lock in that every sidebar destination shows its own title and
// that no page is ever mislabeled "Chat" (the bug that made Fusion Admin,
// the dashboard, and support tickets all read "Chat").
function titleAt(pathname) {
  render(
    <MemoryRouter initialEntries={[pathname]}>
      <DashboardTopbar onMenuClick={() => {}} />
    </MemoryRouter>,
  );
  return screen.getByText((_, el) => el?.className === 'dash-topbar-title');
}

describe('DashboardTopbar title', () => {
  const cases = [
    ['/app/chat', 'Chat'],
    ['/app/fusion', 'Fusion'],
    ['/app/fusion-admin', 'Fusion Admin'],
    ['/app/code-review', 'Code Review'],
    ['/app/councils', 'My Councils'],
    ['/app/councils/new', 'New Council'],
    ['/app/api-keys', 'API Keys & Docs'],
    ['/app/billing', 'Billing & Usage'],
    ['/app/settings', 'Settings'],
    ['/app/referrals', 'Refer & Earn'],
    ['/app/admin/dashboard', 'Dashboard'],
    ['/app/admin/updates', 'Product Updates'],
    ['/app/support/tickets', 'Support tickets'],
  ];

  it.each(cases)('shows %s → "%s"', (path, label) => {
    expect(titleAt(path)).toHaveTextContent(label);
  });

  it('never falls back to "Chat" for an unmapped /app route', () => {
    expect(titleAt('/app/something-new')).toHaveTextContent('Dashboard');
  });

  it('prefers the more specific prefix (fusion-admin, not fusion)', () => {
    // /app/fusion-admin also starts with /app/fusion — the map order must
    // resolve it to "Fusion Admin", not "Fusion".
    expect(titleAt('/app/fusion-admin')).toHaveTextContent('Fusion Admin');
  });
});
