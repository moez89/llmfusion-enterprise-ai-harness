import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import FusionAdminPage from '../pages/FusionAdminPage.jsx';

vi.mock('../api', () => ({
  api: {
    fusionAdmin: vi.fn(),
  },
}));

import { api } from '../api';

const ISSUE = {
  id: '42', title: 'ZeroDivisionError: division by zero',
  culprit: 'backend.council in stage3', level: 'error', count: 7,
  lastSeen: '2026-08-24T10:00:00Z', permalink: 'https://sentry.io/x/42/',
  type: 'ZeroDivisionError', value: 'division by zero',
};

let errorsPayload;
let detailPayload;

const AUDIT_ROWS = Array.from({ length: 60 }, (_, i) => ({
  seq: i + 1,
  ts: 1756000000 + i,
  user_id: `u${i}`,
  org_id: 'acme',
  model: 'council-quick',
  direction: i % 2 ? 'outbound' : 'inbound',
  entity_counts: { EMAIL: 2, IBAN: 1 },
  hash: `h${i}`,
}));

function auditPayload(path) {
  const limit = Number(/limit=(\d+)/.exec(path)[1]);
  const offset = Number(/offset=(\d+)/.exec(path)[1]);
  return {
    store: 'postgres',
    rows: AUDIT_ROWS.slice(offset, offset + limit),
    count: limit,
    total: AUDIT_ROWS.length,
    limit,
    offset,
  };
}

describe('FusionAdminPage', () => {
  beforeEach(() => {
    errorsPayload = { configured: true, project: 'llmfusion-backend', issues: [ISSUE] };
    detailPayload = {
      configured: true,
      issue: ISSUE,
      event: {
        message: 'boom',
        metadata: { type: 'ZeroDivisionError' },
        exception: [{
          type: 'ZeroDivisionError', value: 'division by zero',
          frames: [{ filename: 'council.py', function: 'stage3', lineno: 12 }],
        }],
      },
    };
    vi.clearAllMocks();
    api.fusionAdmin.mockImplementation((path) => {
      if (path === 'audit/status') {
        return Promise.resolve({
          store: 'postgres', rows: 24, valid: true, verified_rows: 24,
          head: 'a'.repeat(64),
        });
      }
      if (path === 'usage') return Promise.resolve({ orgs: [{ org_id: 'acme', model: 'direct', requests: 2, prompt_tokens: 30, completion_tokens: 12 }] });
      if (path === 'vault/stats') return Promise.resolve({ sessions: [{ session_key: 's1', tokens: 3 }] });
      if (path === 'orgs') return Promise.resolve({ orgs: [{ org_id: 'acme', display_name: 'Acme', enabled: true, gateway_key_masked: 'fgk_ab…cd', byok_configured: false }] });
      if (path === 'errors') return Promise.resolve(errorsPayload);
      if (path.startsWith('errors/')) return Promise.resolve(detailPayload);
      if (path.startsWith('audit/export')) return Promise.resolve(auditPayload(path));
      return Promise.resolve({});
    });
  });

  it('renders audit chain as valid with full recompute', async () => {
    render(<MemoryRouter><FusionAdminPage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText('yes (full recompute)')).toBeInTheDocument());
    expect(screen.getByText('postgres')).toBeInTheDocument();
  });

  it('shows usage and org tables', async () => {
    render(<MemoryRouter><FusionAdminPage /></MemoryRouter>);
    await waitFor(() => expect(screen.getAllByText('acme').length).toBeGreaterThan(0));
    expect(screen.getByText('enabled')).toBeInTheDocument();
    expect(screen.getByText('platform pool')).toBeInTheDocument();
  });

  it('flags a broken chain', async () => {
    api.fusionAdmin.mockImplementation((path) => {
      if (path === 'audit/status') return Promise.resolve({ store: 'postgres', rows: 5, valid: false, first_bad_seq: 3, head: 'b'.repeat(64) });
      if (path === 'usage') return Promise.resolve({ orgs: [] });
      if (path === 'vault/stats') return Promise.resolve({ sessions: [] });
      return Promise.resolve({ orgs: [] });
    });
    render(<MemoryRouter><FusionAdminPage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText(/first bad seq 3/)).toBeInTheDocument());
  });

  it('shows a setup hint when Sentry is unconfigured', async () => {
    errorsPayload = { configured: false, issues: [] };
    render(<MemoryRouter><FusionAdminPage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText(/Sentry is not configured/)).toBeInTheDocument());
  });

  it('renders Sentry issues and copies one as markdown', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true });

    render(<MemoryRouter><FusionAdminPage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText(/division by zero/)).toBeInTheDocument());
    expect(screen.getByText('backend.council in stage3')).toBeInTheDocument();

    await userEvent.click(screen.getAllByText('Copy as Markdown')[0]);
    await waitFor(() => expect(writeText).toHaveBeenCalled());
    const md = writeText.mock.calls[0][0];
    expect(md).toContain('## ZeroDivisionError: division by zero');
    expect(md).toContain('- culprit: backend.council in stage3');
    expect(md).toContain('- events: 7');
    await waitFor(() => expect(screen.getByText('Copied!')).toBeInTheDocument());
  });

  it('expands an issue to show the trimmed exception summary', async () => {
    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText: vi.fn() }, configurable: true,
    });
    render(<MemoryRouter><FusionAdminPage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText(/division by zero/)).toBeInTheDocument());
    await userEvent.click(screen.getByText(/ZeroDivisionError: division by zero/));
    await waitFor(() => expect(
      screen.getByText('ZeroDivisionError: division by zero', { selector: 'pre' }),
    ).toBeInTheDocument());
  });

  it('renders the anonymization table newest-first and pages back', async () => {
    render(<MemoryRouter><FusionAdminPage /></MemoryRouter>);
    // newest row (seq 60) leads the table
    await waitFor(() => expect(screen.getAllByText('EMAIL×2 IBAN×1').length).toBe(50));
    // newest-first: the first data row carries the highest seq
    const firstRow = document.querySelectorAll('.fa-card table')[1].querySelectorAll('tbody tr')[0];
    expect(firstRow.textContent).toContain('u59');
    expect(screen.getByText('rows 11–60 of 60')).toBeInTheDocument();

    await userEvent.click(screen.getByText('← older'));
    await waitFor(() => expect(screen.getByText('rows 1–10 of 60')).toBeInTheDocument());
  });

  it('surfaces a load error', async () => {
    api.fusionAdmin.mockRejectedValue(new Error('Admin access required'));
    render(<MemoryRouter><FusionAdminPage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText('Admin access required')).toBeInTheDocument());
  });
});
