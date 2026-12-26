import { useEffect, useRef, useState } from 'react';
import ReactMarkdown from 'react-markdown';
import { api } from '../api';
import './FusionPage.css';

// Enterprise trial chat: every message passes through the Fusion
// anonymization engine (GCC PII -> deterministic tokens) before any model
// sees it; council specs run on tokenized text.
//
// History is CLIENT-SIDE ONLY (localStorage): the trial keeps the consumer
// conversation store untouched; server-side persistence of Fusion chats is a
// follow-up (see TODO.md).

const LS_KEY = 'fusion_history_v1';

function loadHistory() {
  try {
    return JSON.parse(localStorage.getItem(LS_KEY)) || [];
  } catch {
    return [];
  }
}

function saveHistory(list) {
  try {
    localStorage.setItem(LS_KEY, JSON.stringify(list.slice(0, 50)));
  } catch { /* storage full/blocked — history is best-effort */ }
}

// Defence-in-depth for the localStorage sidebar: titles are derived from raw
// user text, so strip the obvious direct identifiers and cap the length before
// anything is written to disk. (The message bodies themselves are the user's
// own copy of their chat; the title is what shows unprompted in the UI.)
const TITLE_MAX = 60;

function makeTitle(text) {
  const redacted = String(text || 'New chat')
    .replace(/[\w.+-]+@[\w-]+\.[\w.-]+/g, '[email]')
    .replace(/\+?\d[\d\s().-]{7,}\d/g, '[number]')
    .replace(/\d{7,}/g, '[number]')
    .replace(/\s+/g, ' ')
    .trim() || 'New chat';
  return redacted.length > TITLE_MAX ? `${redacted.slice(0, TITLE_MAX - 1)}…` : redacted;
}

export default function FusionPage() {
  const [models, setModels] = useState([]);
  const [model, setModel] = useState('direct');
  const [history, setHistory] = useState(loadHistory);
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]); // {role, content}
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const scrollRef = useRef(null);

  useEffect(() => {
    api.fusionModels()
      .then(m => setModels((m.data || []).map(x => x.id)))
      .catch(e => setError(e.message || 'Fusion unavailable'));
  }, []);

  useEffect(() => {
    if (scrollRef.current) scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
  }, [messages]);

  function persist(messagesNext, id) {
    const convId = id || activeId || `web-${Date.now()}`;
    if (!id) setActiveId(convId);
    setHistory(prev => {
      const others = prev.filter(h => h.id !== convId);
      const next = [
        {
          id: convId,
          title: makeTitle((messagesNext.find(m => m.role === 'user') || {}).content),
          updated: Date.now(),
          messages: messagesNext,
        },
        ...others,
      ];
      saveHistory(next);
      return next;
    });
    return convId;
  }

  function openChat(id) {
    const h = history.find(x => x.id === id);
    if (!h) return;
    setActiveId(id);
    setMessages(h.messages);
    setError('');
  }

  function newChat() {
    setActiveId(null);
    setMessages([]);
    setError('');
  }

  function clearAll() {
    if (!window.confirm('Delete all local Fusion history?')) return;
    localStorage.removeItem(LS_KEY);
    setHistory([]);
    newChat();
  }

  async function send() {
    const text = input.trim();
    if (!text || busy) return;
    setError('');
    setBusy(true);
    const next = [...messages, { role: 'user', content: text }];
    const convId = persist(next);
    setMessages([...next, { role: 'assistant', content: '' }]);
    setInput('');
    let acc = '';
    try {
      await api.fusionChat(
        { model, messages: next, conversationId: convId },
        delta => {
          acc += delta;
          setMessages([...next, { role: 'assistant', content: acc }]);
        },
        () => setBusy(false),
      );
    } catch (e) {
      // Failure surfaces as a non-persisted banner; the empty assistant turn
      // must never reach localStorage (it would reopen as a blank reply).
      setError(e.message || 'Fusion request failed');
    } finally {
      // persist once, after the stream settles (avoids setState-in-updater)
      if (acc) persist([...next, { role: 'assistant', content: acc }], convId);
      setBusy(false);
    }
  }

  return (
    <div className="fusion-page">
      <div className="fusion-head">
        <h1>Fusion</h1>
        <span className="fusion-sub">
          Enterprise chat — PII is tokenized before any model sees it
        </span>
        <select data-testid="fusion-model-select" value={model} onChange={e => setModel(e.target.value)} className="fusion-model">
          {(models.length ? models : ['direct']).map(id => (
            <option key={id} value={id}>{id}</option>
          ))}
        </select>
        <button data-testid="fusion-new-chat" className="fusion-new" onClick={newChat}>New chat</button>
      </div>

      <div className="fusion-cols">
        <aside className="fusion-side">
          <div className="fusion-side-label">History (this browser)</div>
          {history.map(h => (
            <button
              key={h.id}
              data-testid="fusion-history-item"
              className={`fusion-hist ${h.id === activeId ? 'active' : ''}`}
              onClick={() => openChat(h.id)}
              title={h.title}
            >
              {h.title.slice(0, 42)}
            </button>
          ))}
          {history.length > 0 && (
            <button data-testid="fusion-clear-history" className="fusion-clear" onClick={clearAll}>Clear history</button>
          )}
        </aside>

        <div className="fusion-main">
          <div className="fusion-scroll" ref={scrollRef}>
            {messages.length === 0 && (
              <div className="fusion-empty">
                Ask anything. Emirates IDs, emails and phone numbers in your
                message are replaced with opaque tokens; the reply resolves
                them back for you only.
              </div>
            )}
            {messages.map((m, i) => (
              <div key={i} className={`fusion-msg ${m.role}`}>
                <div className="fusion-msg-role">{m.role === 'user' ? 'You' : 'Fusion'}</div>
                {m.role === 'assistant' && m.content ? (
                  <div className="fusion-msg-body markdown-content">
                    <ReactMarkdown>{m.content}</ReactMarkdown>
                  </div>
                ) : (
                  <div className="fusion-msg-body">{m.content || '…'}</div>
                )}
              </div>
            ))}
          </div>

          {error && <div className="fusion-error">{error}</div>}

          <div className="fusion-composer">
            <textarea
              data-testid="fusion-composer-input"
              rows={3}
              value={input}
              placeholder="Message Fusion…"
              onChange={e => setInput(e.target.value)}
              onKeyDown={e => {
                if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); }
              }}
            />
            <button data-testid="fusion-send" onClick={send} disabled={busy || !input.trim()}>
              {busy ? 'Thinking…' : 'Send'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
