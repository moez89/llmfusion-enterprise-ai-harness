import { useEffect, useRef, useState } from 'react';
import SupportMessage from './SupportMessage';
import { supportApi } from './support-api';
import './SupportPanel.css';

const WELCOME = {
  role: 'assistant',
  content:
    "Hi, I'm **Alex** — the LLM Fusion support assistant. Ask me anything about councils, billing, or how the deliberation works. " +
    "If I can't help, I'll loop in a teammate.",
};

const MAX_ATTACHMENT_BYTES = 1_000_000;

export default function SupportPanel({ onClose }) {
  const [messages, setMessages] = useState([WELCOME]);
  const [input, setInput] = useState('');
  const [attachment, setAttachment] = useState(null);
  const [sending, setSending] = useState(false);
  const [ticketId, setTicketId] = useState(null);
  const [handedOff, setHandedOff] = useState(false);
  const [error, setError] = useState(null);
  const [guides, setGuides] = useState([]);
  const scrollRef = useRef(null);

  useEffect(() => {
    supportApi.listGuides().then(setGuides).catch(() => {});
  }, []);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, sending]);

  const send = async ({ requestHuman = false } = {}) => {
    const text = input.trim();
    if (!requestHuman && !text) return;
    if (sending) return;
    setError(null);

    const userMsg = {
      role: 'user',
      content: requestHuman ? '(Asked to talk to a human)' : text,
      attachments: attachment ? [{ mime: attachment.mime }] : null,
    };
    setMessages(prev => [...prev, userMsg]);
    setInput('');
    const sendAttachment = attachment;
    setAttachment(null);
    setSending(true);

    try {
      const result = await supportApi.chat({
        ticket_id: ticketId,
        message: requestHuman ? "I'd like to talk to a human, please." : text,
        attachments: sendAttachment ? [{ mime: sendAttachment.mime, data_b64: sendAttachment.data_b64 }] : null,
        request_human: requestHuman,
      });
      setTicketId(result.ticket_id);
      if (result.handoff) setHandedOff(true);
      setMessages(prev => [...prev, { role: 'assistant', content: result.reply }]);
    } catch (err) {
      setError(err?.message || 'Something went wrong. Please try again.');
      // Roll back the optimistic user message.
      setMessages(prev => prev.slice(0, -1));
    } finally {
      setSending(false);
    }
  };

  const onPickFile = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = ''; // allow re-picking the same file
    if (!file) return;
    if (!file.type.startsWith('image/')) {
      setError('Only images can be attached.');
      return;
    }
    if (file.size > MAX_ATTACHMENT_BYTES) {
      setError('Image must be under 1 MB.');
      return;
    }
    const buf = await file.arrayBuffer();
    const bytes = new Uint8Array(buf);
    let binary = '';
    for (let i = 0; i < bytes.length; i++) binary += String.fromCharCode(bytes[i]);
    const data_b64 = btoa(binary);
    setAttachment({ mime: file.type, data_b64, name: file.name });
    setError(null);
  };

  const onKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  };

  return (
    <div className="support-panel" role="dialog" aria-label="Support chat">
      <div className="support-panel-header">
        <div className="support-panel-title">
          <span className="support-panel-avatar">A</span>
          <div>
            <div className="support-panel-name">Alex</div>
            <div className="support-panel-sub">LLM Fusion support</div>
          </div>
        </div>
        <button data-testid="support-close" className="support-panel-close" onClick={onClose} aria-label="Close">×</button>
      </div>

      {handedOff && (
        <div className="support-panel-banner">
          Handed off to support · we'll reply within 24 hours
        </div>
      )}

      <div className="support-panel-scroll" ref={scrollRef}>
        {messages.map((m, i) => (
          <SupportMessage
            key={i}
            role={m.role}
            content={m.content}
            guides={guides}
            attachments={m.attachments}
          />
        ))}
        {sending && (
          <div className="support-msg assistant">
            <div className="support-msg-body support-typing">Alex is typing…</div>
          </div>
        )}
      </div>

      {error && <div className="support-panel-error">{error}</div>}

      <div className="support-panel-composer">
        {attachment && (
          <div className="support-attachment-chip">
            📎 {attachment.name}
            <button data-testid="support-attachment-remove" onClick={() => setAttachment(null)} aria-label="Remove attachment">×</button>
          </div>
        )}
        <div className="support-composer-row">
          <label className="support-attach-btn" title="Attach screenshot">
            <input data-testid="support-attach-input" type="file" accept="image/*" onChange={onPickFile} hidden />
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48" />
            </svg>
          </label>
          <textarea
            data-testid="support-input"
            className="support-input"
            placeholder={handedOff
              ? 'Add anything else for the team…'
              : 'Ask Alex about LLM Fusion…'}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={onKeyDown}
            rows={2}
            maxLength={2000}
          />
          <button
            data-testid="support-send"
            className="support-send"
            onClick={() => send()}
            disabled={sending || (!input.trim() && !attachment)}
          >
            Send
          </button>
        </div>
        {!handedOff && (
          <button
            data-testid="support-human"
            className="support-human-btn"
            onClick={() => send({ requestHuman: true })}
            disabled={sending}
          >
            Talk to a human
          </button>
        )}
      </div>
    </div>
  );
}
