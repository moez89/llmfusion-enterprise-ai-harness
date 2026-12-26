import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import FusionPage from '../pages/FusionPage.jsx';

// api is mocked at module level; the page imports { api } from '../api'
vi.mock('../api', () => ({
  api: {
    fusionModels: vi.fn(),
    fusionChat: vi.fn(),
  },
}));

import { api } from '../api';

describe('FusionPage', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    localStorage.clear();
    api.fusionModels.mockResolvedValue({ data: [{ id: 'direct' }, { id: 'council-quick' }] });
    api.fusionChat.mockResolvedValue(undefined);
  });

  it('renders the design-system header and model picker', async () => {
    render(<MemoryRouter><FusionPage /></MemoryRouter>);
    expect(screen.getByText('Fusion')).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole('combobox')).toBeInTheDocument());
    const picker = screen.getByRole('combobox');
    expect(picker).toHaveValue('direct');
    expect(screen.getByRole('option', { name: 'council-quick' })).toBeInTheDocument();
  });

  it('sends a message, streams the reply, and persists history', async () => {
    api.fusionChat.mockImplementation(async (_args, onDelta, onDone) => {
      onDelta('PONG');
      onDone();
    });
    render(<MemoryRouter><FusionPage /></MemoryRouter>);
    const box = screen.getByPlaceholderText('Message Fusion…');
    await userEvent.type(box, 'hello{Enter}');

    await waitFor(() => expect(screen.getByText('PONG')).toBeInTheDocument());
    // history written to localStorage with the user's message as title
    const hist = JSON.parse(localStorage.getItem('fusion_history_v1'));
    expect(hist).toHaveLength(1);
    expect(hist[0].title).toBe('hello');
    expect(hist[0].messages.at(-1).content).toBe('PONG');
  });

  it('reopens a stored conversation from the sidebar', async () => {
    localStorage.setItem('fusion_history_v1', JSON.stringify([{
      id: 'c1', title: 'old chat', updated: 1,
      messages: [{ role: 'user', content: 'old chat' }, { role: 'assistant', content: 'old reply' }],
    }]));
    render(<MemoryRouter><FusionPage /></MemoryRouter>);
    await userEvent.click(screen.getByTitle('old chat'));
    expect(screen.getByText('old reply')).toBeInTheDocument();
  });

  it('shows an error banner when the request fails', async () => {
    api.fusionChat.mockRejectedValue(new Error('boom'));
    render(<MemoryRouter><FusionPage /></MemoryRouter>);
    await userEvent.type(screen.getByPlaceholderText('Message Fusion…'), 'hi{Enter}');
    await waitFor(() => expect(screen.getByText('boom')).toBeInTheDocument());
  });

  it('renders assistant replies as markdown', async () => {
    api.fusionChat.mockImplementation(async (_args, onDelta, onDone) => {
      onDelta('a **bold** claim');
      onDone();
    });
    render(<MemoryRouter><FusionPage /></MemoryRouter>);
    await userEvent.type(screen.getByPlaceholderText('Message Fusion…'), 'hello{Enter}');
    await waitFor(() => expect(screen.getByText('bold')).toBeInTheDocument());
    expect(screen.getByText('bold').tagName).toBe('STRONG');
    expect(document.querySelector('.fusion-msg-body.markdown-content')).toBeTruthy();
  });

  it('does not persist an empty assistant turn when the send fails', async () => {
    api.fusionChat.mockRejectedValue(new Error('boom'));
    render(<MemoryRouter><FusionPage /></MemoryRouter>);
    await userEvent.type(screen.getByPlaceholderText('Message Fusion…'), 'hi{Enter}');
    await waitFor(() => expect(screen.getByText('boom')).toBeInTheDocument());
    const hist = JSON.parse(localStorage.getItem('fusion_history_v1'));
    expect(hist).toHaveLength(1);
    // only the user turn survives — no blank assistant reply on disk
    expect(hist[0].messages).toHaveLength(1);
    expect(hist[0].messages[0].role).toBe('user');
  });

  it('truncates and redacts stored history titles', async () => {
    api.fusionChat.mockImplementation(async (_args, onDelta, onDone) => {
      onDelta('ok'); onDone();
    });
    render(<MemoryRouter><FusionPage /></MemoryRouter>);
    const box = screen.getByPlaceholderText('Message Fusion…');
    await userEvent.type(box, `call +971 50 123 4567 about ${'x'.repeat(80)}{Enter}`);
    await waitFor(() => expect(screen.getByText('ok')).toBeInTheDocument());
    const hist = JSON.parse(localStorage.getItem('fusion_history_v1'));
    expect(hist[0].title).toContain('call [number] about');
    expect(hist[0].title).not.toContain('971');
    expect(hist[0].title).toHaveLength(60);
    expect(hist[0].title.endsWith('…')).toBe(true);
  });

  it('stores a redacted title after a real send', async () => {
    api.fusionChat.mockImplementation(async (_args, onDelta, onDone) => {
      onDelta('ok'); onDone();
    });
    render(<MemoryRouter><FusionPage /></MemoryRouter>);
    await userEvent.type(
      screen.getByPlaceholderText('Message Fusion…'),
      'reset a.person@example.com please{Enter}',
    );
    await waitFor(() => expect(screen.getByText('ok')).toBeInTheDocument());
    const hist = JSON.parse(localStorage.getItem('fusion_history_v1'));
    expect(hist[0].title).toBe('reset [email] please');
    expect(JSON.stringify(hist[0].title)).not.toContain('example.com');
  });
});
