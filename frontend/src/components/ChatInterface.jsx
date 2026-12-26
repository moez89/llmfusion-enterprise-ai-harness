import { useState, useEffect, useRef } from 'react';
import ReactMarkdown from 'react-markdown';
import Stage1 from './Stage1';
import Stage2 from './Stage2';
import Stage3 from './Stage3';
import CouncilSelector from './CouncilSelector';
import CouncilProgress from './CouncilProgress';
import NotificationOptIn from './NotificationOptIn';
import ErrorBoundary from './ErrorBoundary';
import ChairmanClarification from './ChairmanClarification';
import ChairmanFollowup from './ChairmanFollowup';
import { api, userFacingError } from '../api';
import './ChatInterface.css';

// Mirrors backend EFFORT_FAMILY_PREFIXES (backend/routers/councils.py):
// OpenAI/Grok-style models take the "Effort high" dial; every other
// reasoning-capable model takes "Reasoning high" (extended thinking).
const EFFORT_FAMILY_PREFIXES = ['openai/', 'x-ai/'];
const normalizeModelId = (id) => (id || '').replace(/^~/, '');
const isEffortFamily = (id) => EFFORT_FAMILY_PREFIXES.some(p => normalizeModelId(id).startsWith(p));

// Per-conversation persistence for the effort toggles (default OFF for new
// conversations). Keyed by conversation id; 'pending' holds the state chosen
// on the landing composer before its conversation exists.
const EFFORT_TOGGLES_KEY = 'llm-fusion:effort-toggles';
const OFF_TOGGLES = { reasoningHigh: false, effortHigh: false };
const loadEffortToggles = (convId) => {
  try {
    const all = JSON.parse(localStorage.getItem(EFFORT_TOGGLES_KEY) || '{}');
    return { ...OFF_TOGGLES, ...(all[convId ?? 'pending'] || {}) };
  } catch {
    return { ...OFF_TOGGLES };
  }
};
const saveEffortToggles = (convId, toggles) => {
  try {
    const all = JSON.parse(localStorage.getItem(EFFORT_TOGGLES_KEY) || '{}');
    all[convId ?? 'pending'] = toggles;
    localStorage.setItem(EFFORT_TOGGLES_KEY, JSON.stringify(all));
  } catch { /* private mode / quota — toggles just won't persist */ }
};

export default function ChatInterface({
  conversation,
  onSendMessage,
  onCouncilRerun,            // Option C — (messageId, rewrittenQuestion, accepted) => Promise
  isLoading,
  councils = [],
  activeCouncilId,
  onCouncilChange,
  modelRegistry = {},
}) {
  const [input, setInput] = useState('');
  const [exporting, setExporting] = useState(false);
  const [attachments, setAttachments] = useState([]); // {filename, text, char_count, truncated}
  const [attaching, setAttaching] = useState(false);
  const [attachError, setAttachError] = useState(null);
  const [effortToggles, setEffortToggles] = useState(() => loadEffortToggles(conversation?.id));
  const fileInputRef = useRef(null);
  const messagesEndRef = useRef(null);
  const containerRef = useRef(null);
  const userScrolledUpRef = useRef(false);
  const prevConversationIdRef = useRef(null);
  const prevToggleConvIdRef = useRef(conversation?.id ?? null);

  // Keep the toggles per-conversation. When the landing composer's send
  // creates the conversation (null → id), carry the chosen state over to the
  // new id instead of resetting to the stored (empty) state.
  useEffect(() => {
    const convId = conversation?.id ?? null;
    if (convId === prevToggleConvIdRef.current) return;
    const cameFromPending = prevToggleConvIdRef.current === null && convId !== null;
    prevToggleConvIdRef.current = convId;
    if (cameFromPending) {
      saveEffortToggles(convId, effortToggles);
    } else {
      setEffortToggles(loadEffortToggles(convId));
    }
  }, [conversation?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const toggleEffort = (key) => {
    setEffortToggles(prev => {
      const next = { ...prev, [key]: !prev[key] };
      saveEffortToggles(conversation?.id ?? null, next);
      return next;
    });
  };

  const SCROLL_THRESHOLD = 100;

  const isNearBottom = () => {
    const el = containerRef.current;
    if (!el) return true;
    return el.scrollHeight - el.scrollTop - el.clientHeight <= SCROLL_THRESHOLD;
  };

  const scrollToBottom = () => {
    const el = containerRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  };

  const handleScroll = () => {
    userScrolledUpRef.current = !isNearBottom();
  };

  useEffect(() => {
    const convId = conversation?.id ?? null;
    if (convId !== prevConversationIdRef.current) {
      prevConversationIdRef.current = convId;
      userScrolledUpRef.current = false;
      scrollToBottom();
      return;
    }
    if (!userScrolledUpRef.current) {
      scrollToBottom();
    }
  }, [conversation]);

  // When the backend persists to R2 each attachment carries an `id`; the server
  // resolves it on send (text → splice into content, image → fetch + multimodal).
  // When R2 isn't configured, the backend returns the legacy inline shape and we
  // splice it client-side (kept for local dev / first-time deploy without R2 env).
  const buildSendArgs = () => {
    const persisted = attachments.filter(a => a.id);
    const inline = attachments.filter(a => !a.id);

    const parts = [input.trim()];
    const imageDataUrls = [];
    for (const a of inline) {
      if (a.kind === 'image') {
        imageDataUrls.push(a.data_url);
      } else {
        const note = a.truncated ? ' (truncated)' : '';
        parts.push(`\n\n--- Attached: ${a.filename}${note} ---\n${a.text}`);
      }
    }
    return {
      content: parts.join('').trim(),
      imageDataUrls,
      attachmentIds: persisted.map(a => a.id),
    };
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!input.trim() || isLoading || attaching) return;
    const { content, imageDataUrls, attachmentIds } = buildSendArgs();
    onSendMessage(content, {
      imageDataUrls,
      attachmentIds,
      reasoningHigh: effortToggles.reasoningHigh,
      effortHigh: effortToggles.effortHigh,
    });
    setInput('');
    setAttachments([]);
    setAttachError(null);
    userScrolledUpRef.current = false;
  };

  const handleAttachClick = () => {
    setAttachError(null);
    fileInputRef.current?.click();
  };

  const handleFileChange = async (e) => {
    const files = Array.from(e.target.files || []);
    e.target.value = ''; // allow re-selecting the same file
    if (files.length === 0) return;
    setAttaching(true);
    setAttachError(null);
    try {
      for (const f of files) {
        const result = await api.uploadAttachment(f);
        setAttachments(prev => [...prev, result]);
      }
    } catch (err) {
      setAttachError(userFacingError(err, 'Failed to upload file'));
    } finally {
      setAttaching(false);
    }
  };

  const removeAttachment = (idx) => {
    setAttachments(prev => {
      const att = prev[idx];
      // Persisted attachment — best-effort soft-delete on the server. Don't
      // block the UI on it; the row gets a `deleted_at` either way.
      if (att?.id) api.deleteAttachment(att.id).catch(() => {});
      return prev.filter((_, i) => i !== idx);
    });
  };

  // Mixed-capability warning: when any image is attached and the active council
  // contains members that don't support image input, surface a banner. We don't
  // block the send — the user is asked to interpret the answer accordingly.
  const activeCouncil = councils.find(c => c.id === activeCouncilId);
  const memberModels = activeCouncil?.member_models ?? [];
  const hasImageAttachment = attachments.some(a => a.kind === 'image');
  let imageWarning = null;
  if (hasImageAttachment && memberModels.length > 0) {
    const visionMembers = memberModels.filter(id => modelRegistry?.[id]?.supports_images);
    const blindMembers = memberModels.filter(id => modelRegistry?.[id]?.supports_images === false);
    if (blindMembers.length > 0) {
      imageWarning = {
        total: memberModels.length,
        blind: blindMembers.length,
        vision: visionMembers.length,
        visionNames: visionMembers.map(id => modelRegistry[id]?.name || id),
      };
    }
  }

  // Which active-council models each toggle would flip to high effort.
  // Mirrors the backend's model-aware resolution: family split by provider
  // prefix, gated on the catalogue's supports_reasoning flag (unknown models
  // count, matching the backend's fail-open behavior).
  const councilAllModels = activeCouncil
    ? [...memberModels, activeCouncil.chairman_model].filter(Boolean)
    : [];
  const affectedByToggle = (effortFamily) => councilAllModels.filter((id) => {
    if (isEffortFamily(id) !== effortFamily) return false;
    const reg = modelRegistry?.[id] || modelRegistry?.[normalizeModelId(id)];
    return !reg || reg.supports_reasoning !== false;
  });
  const reasoningAffected = affectedByToggle(false);
  const effortAffected = affectedByToggle(true);

  const handleKeyDown = (e) => {
    // Submit on Enter (without Shift)
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  const messages = conversation?.messages ?? [];
  const hasMessages = messages.length > 0;
  // Collapse the selector only once a conversation actually has content or
  // is mid-generation. An empty conversation (just created, or a saved-but-
  // unused one) must stay expanded so the user can still switch councils.
  const collapsed = hasMessages || isLoading;

  // Export is only meaningful for a persisted conversation that has at least one
  // assistant turn. Hide while a turn is still streaming so users don't download
  // a half-finished transcript.
  const canExport = Boolean(
    conversation?.id && !isLoading && messages.some(m => m.role === 'assistant' && m.stage3)
  );

  const handleExport = async () => {
    if (!conversation?.id || exporting) return;
    setExporting(true);
    try {
      await api.exportConversation(conversation.id);
    } catch (err) {
      console.error('Export failed', err);
      alert('Failed to export conversation. Please try again.');
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="chat-interface">
      <CouncilSelector
        councils={councils}
        activeCouncilId={activeCouncilId}
        onSelect={onCouncilChange}
        collapsed={collapsed}
        working={isLoading}
        councilName={conversation?.council_name}
      />

      {canExport && (
        <div className="chat-toolbar">
          <button
            data-testid="chat-export"
            type="button"
            className="chat-toolbar-btn"
            onClick={handleExport}
            disabled={exporting}
            title="Download this conversation as Markdown"
          >
            {exporting ? 'Exporting…' : 'Download .md'}
          </button>
        </div>
      )}

      <div className="messages-container" ref={containerRef} onScroll={handleScroll}>
        {!hasMessages ? (
          <div className="empty-state">
            <h2>{conversation ? 'Start a conversation' : 'Welcome to LLM Fusion'}</h2>
            <p>Pick a council above and ask anything to consult the council.</p>
          </div>
        ) : (
          <ErrorBoundary>
            {messages.map((msg, index) => (
              <div key={index} className="message-group">
                {msg.role === 'user' ? (
                  <div className="user-message">
                    <div className="message-label">You</div>
                    <div className="message-content">
                      <div className="markdown-content">
                        <ReactMarkdown>{msg.content}</ReactMarkdown>
                      </div>
                    </div>
                    {(msg.attachments?.length ?? 0) > 0 && (
                      <div className="message-attachments">
                        {msg.attachments.map((a) => (
                          <span
                            key={a.id}
                            className={`attachment-chip attachment-chip-${a.kind}`}
                            title={`${a.size_bytes.toLocaleString()} bytes · ${a.mime_type}`}
                          >
                            <span className="attachment-icon" aria-hidden="true">
                              {a.kind === 'image' ? '🖼️' : '📄'}
                            </span>
                            <span className="attachment-name">{a.filename}</span>
                            <span className="attachment-meta">
                              {(a.size_bytes / 1024).toFixed(0)} KB
                            </span>
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="assistant-message">
                    {/* Single attribution: outer label only for the council fan-out
                        path. Chairman-led turns (clarification / chairman_only) carry
                        their own inline attribution inside the card. */}
                    {(!msg.turn_type || msg.turn_type === 'council_run') && (
                      <div className="message-label">LLM Fusion</div>
                    )}

                    {/* Option C — chairman screened the question and asked for context */}
                    {msg.turn_type === 'clarification' && (
                      <ChairmanClarification
                        content={msg.content}
                        clarifyingQuestions={msg.clarifying_questions || msg.metadata?.clarifying_questions}
                        roundNumber={msg.round_number || msg.metadata?.round_number}
                      />
                    )}

                    {/* Option C — chairman answered a follow-up directly */}
                    {msg.turn_type === 'chairman_only' && (
                      <ChairmanFollowup
                        content={msg.content}
                        suggestsCouncilRerun={msg.escalation_suggested || msg.suggests_council_rerun}
                        rewrittenQuestion={msg.rewritten_question || msg.metadata?.rewritten_question}
                        rationale={msg.rationale || msg.metadata?.rationale || ''}
                        escalationAccepted={msg.escalation_accepted}
                        rerunInFlight={isLoading}
                        onCouncilRerun={({ accepted }) =>
                          onCouncilRerun?.(
                            msg.id,
                            msg.rewritten_question || msg.metadata?.rewritten_question,
                            accepted,
                          )
                        }
                      />
                    )}

                    {/* Chairman call in flight — show a brief loading line */}
                    {msg.loading?.chairman && !msg.turn_type && (
                      <div className="stage-loading">
                        <div className="spinner"></div>
                        <span>Chairman is reviewing your question…</span>
                      </div>
                    )}

                    {/* Council-run path: resume banner + Stage 1/2/3 — unchanged behavior */}
                    {(!msg.turn_type || msg.turn_type === 'council_run') && (
                      <>
                        {/* Resume banner + notify opt-in while this turn is still working */}
                        {msg.status === 'generating' && (
                          <>
                            <div className="resume-banner">
                              The council is deliberating. You can switch tabs or close this
                              page — the answer keeps generating and will be here when you return.
                            </div>
                            <NotificationOptIn />
                          </>
                        )}

                        {/* Stage 1 */}
                        {msg.loading?.stage1 && (
                          <CouncilProgress
                            models={msg.councilModels}
                            progress={msg.progress?.stage1}
                            active
                            label="Stage 1 · individual responses"
                          />
                        )}
                        {msg.loading?.stage1 && Object.keys(msg.stream?.stage1 || {}).length > 0 && (
                          <ErrorBoundary>
                            <Stage1
                              streaming
                              responses={Object.entries(msg.stream.stage1).map(([model, response]) => ({ model, response }))}
                            />
                          </ErrorBoundary>
                        )}
                        {msg.stage1 && (
                          <ErrorBoundary>
                            <Stage1 responses={msg.stage1} />
                          </ErrorBoundary>
                        )}

                        {/* Stage 2 */}
                        {msg.loading?.stage2 && (
                          <CouncilProgress
                            models={msg.councilModels}
                            progress={msg.progress?.stage2}
                            active
                            label="Stage 2 · peer rankings"
                          />
                        )}
                        {msg.stage2 && (
                          <ErrorBoundary>
                            <Stage2
                              rankings={msg.stage2}
                              labelToModel={msg.metadata?.label_to_model}
                              aggregateRankings={msg.metadata?.aggregate_rankings}
                            />
                          </ErrorBoundary>
                        )}

                        {/* Stage 3 */}
                        {msg.loading?.stage3 && (
                          msg.stream?.stage3
                            ? <ErrorBoundary>
                                <Stage3 streaming finalResponse={{ model: activeCouncil?.chairman_model || '', response: msg.stream.stage3 }} />
                              </ErrorBoundary>
                            : (
                              <div className="stage-loading">
                                <div className="spinner"></div>
                                <span>Chairman is synthesizing the final answer…</span>
                              </div>
                            )
                        )}
                        {msg.stage3 && (
                          <ErrorBoundary>
                            <Stage3 finalResponse={msg.stage3} />
                          </ErrorBoundary>
                        )}
                      </>
                    )}

                    {msg.status === 'failed' && (
                      <div className="stage-error">
                        {msg.errorKind === 'credits' ? (
                          <>
                            {msg.error || 'You’re out of credits.'}{' '}
                            <a data-testid="chat-recharge-link" href="/app/billing">Recharge your balance</a> to continue.
                          </>
                        ) : (
                          <>Something interrupted this answer{msg.error ? `: ${msg.error}` : '.'} Please try again.</>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </div>
            ))}
          </ErrorBoundary>
        )}

        {isLoading && (
          <div className="loading-indicator">
            <div className="spinner"></div>
            <span>Consulting the council...</span>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      <form className="input-form" onSubmit={handleSubmit}>
        <div className="input-stack">
          {imageWarning && (
            <div className="image-warning" role="status">
              <strong>{imageWarning.blind} of {imageWarning.total} models</strong> in this
              council can&apos;t see images. Their Stage&nbsp;2 ranking will rely on the text
              caption and on what vision-capable members described.
              {imageWarning.vision > 0 && (
                <> Vision-capable: <em>{imageWarning.visionNames.join(', ')}</em>.</>
              )}
            </div>
          )}
          {(attachments.length > 0 || attaching || attachError) && (
            <div className="attachment-row">
              {attachments.map((a, i) => {
                const meta = a.kind === 'image'
                  ? `${(a.size_bytes / 1024).toFixed(0)} KB · ${a.mime_type.replace('image/', '')}`
                  : `${(a.char_count / 1000).toFixed(1)}k chars${a.truncated ? ' · truncated' : ''}`;
                return (
                  <span
                    key={i}
                    className={`attachment-chip attachment-chip-${a.kind}`}
                    title={a.kind === 'image' ? `${a.size_bytes.toLocaleString()} bytes` : `${a.char_count.toLocaleString()} chars`}
                  >
                    <span className="attachment-icon" aria-hidden="true">
                      {a.kind === 'image' ? '🖼️' : '📄'}
                    </span>
                    <span className="attachment-name">{a.filename}</span>
                    <span className="attachment-meta">{meta}</span>
                    <button
                      data-testid="chat-attachment-remove"
                      type="button"
                      className="attachment-remove"
                      onClick={() => removeAttachment(i)}
                      aria-label={`Remove ${a.filename}`}
                      disabled={isLoading}
                    >×</button>
                  </span>
                );
              })}
              {attaching && <span className="attachment-status">Extracting…</span>}
              {attachError && <span className="attachment-error">{attachError}</span>}
            </div>
          )}
          <textarea
            data-testid="chat-composer-input"
            className="message-input"
            placeholder="Ask your question... (Shift+Enter for new line, Enter to send)"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={isLoading}
            rows={3}
          />
          <div className="effort-toggles" role="group" aria-label="Reasoning effort">
            <button
              data-testid="chat-reasoning-toggle"
              type="button"
              className={`effort-toggle${effortToggles.reasoningHigh ? ' active' : ''}`}
              onClick={() => toggleEffort('reasoningHigh')}
              aria-pressed={effortToggles.reasoningHigh}
              title={`Flips extended-thinking models (Claude, Gemini, DeepSeek-R1, …) to high reasoning effort for the next query. Other models run as-is.${councilAllModels.length ? ` Applies to ${reasoningAffected.length} of ${councilAllModels.length} models in this council.` : ''}`}
            >
              🧠 Reasoning high
              {councilAllModels.length > 0 && (
                <span className="effort-toggle-count">{reasoningAffected.length}/{councilAllModels.length}</span>
              )}
            </button>
            <button
              data-testid="chat-effort-toggle"
              type="button"
              className={`effort-toggle${effortToggles.effortHigh ? ' active' : ''}`}
              onClick={() => toggleEffort('effortHigh')}
              aria-pressed={effortToggles.effortHigh}
              title={`Flips effort-dial models (GPT / o-series, Grok) to effort=high for the next query. Other models run as-is.${councilAllModels.length ? ` Applies to ${effortAffected.length} of ${councilAllModels.length} models in this council.` : ''}`}
            >
              ⚡ Effort high
              {councilAllModels.length > 0 && (
                <span className="effort-toggle-count">{effortAffected.length}/{councilAllModels.length}</span>
              )}
            </button>
            {(effortToggles.reasoningHigh || effortToggles.effortHigh) && (
              <span className="effort-toggle-warning" role="status">
                ⚠️ High effort uses more tokens — expect slower, costlier answers on affected models.
              </span>
            )}
          </div>
        </div>
        <input
          data-testid="chat-file-input"
          ref={fileInputRef}
          type="file"
          accept=".pdf,.md,.markdown,.txt,.csv,.json,.yml,.yaml,.html,.htm,.xml,.log,.png,.jpg,.jpeg,.webp,.gif"
          multiple
          style={{ display: 'none' }}
          onChange={handleFileChange}
        />
        <button
          data-testid="chat-attach"
          type="button"
          className="attach-button"
          onClick={handleAttachClick}
          disabled={isLoading || attaching}
          title="Attach PDF, Markdown, text, or image files"
          aria-label="Attach file"
        >
          📎
        </button>
        <button
          data-testid="chat-send"
          type="submit"
          className="send-button"
          disabled={!input.trim() || isLoading || attaching}
        >
          Send
        </button>
      </form>
    </div>
  );
}
