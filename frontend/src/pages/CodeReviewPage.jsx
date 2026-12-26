import { useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { api, userFacingError } from '../api';
import CouncilSelector from '../components/CouncilSelector';
import NotificationOptIn from '../components/NotificationOptIn';
import Stage1 from '../components/Stage1';
import Stage2 from '../components/Stage2';
import Stage3 from '../components/Stage3';
import { fireReadyNotification } from '../notifications';
import './CodeReviewPage.css';

const POLL_INTERVAL_MS = 4000;       // detail-poll cadence while waiting on a single run
const LIST_REFRESH_INTERVAL_MS = 30000;  // history-list refresh while any row is in flight

const LEVELS = [
  { id: 'low', label: 'Low', note: 'Quick scan' },
  { id: 'medium', label: 'Medium', note: 'Balanced' },
  { id: 'high', label: 'High', note: 'Deepest, slower' },
];

export default function CodeReviewPage() {
  const [councils, setCouncils] = useState([]);
  const [councilId, setCouncilId] = useState(null);
  const [level, setLevel] = useState('medium');

  const [tab, setTab] = useState('url');       // 'url' | 'zip' | 'github'
  const [gitUrl, setGitUrl] = useState('');
  const [zipFile, setZipFile] = useState(null);
  const [focus, setFocus] = useState('');

  // GitHub connect state.
  const [github, setGithub] = useState({ configured: false, connected: false, login: null });
  const [repos, setRepos] = useState([]);
  const [repoFilter, setRepoFilter] = useState('');
  const [selectedRepo, setSelectedRepo] = useState('');
  const [reposLoading, setReposLoading] = useState(false);

  const location = useLocation();
  const navigate = useNavigate();

  const [ingesting, setIngesting] = useState(false);
  const [ingest, setIngest] = useState(null);  // ingest summary once connected
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null);  // { stage1, stage2, stage3, metadata }
  const [error, setError] = useState(null);
  const [progress, setProgress] = useState(0);  // 0-100, drives the button fill while running

  // Past reviews — every status the user has touched (running / failed /
  // reviewed). We used to filter to `reviewed` only, which meant the list was
  // permanently empty for anyone whose runs were getting silently lost to the
  // request-lifecycle bug.
  const [pastReviews, setPastReviews] = useState([]);
  const [viewingPastId, setViewingPastId] = useState(null);
  const [viewingPastStatus, setViewingPastStatus] = useState(null);
  const [loadingPast, setLoadingPast] = useState(false);

  // Polling control: the SSE stream may die before a long review finishes
  // (Railway proxy ~5 min). When that happens we fall back to polling the
  // detail endpoint until the row terminates. These refs let multiple code
  // paths (the SSE error branch, history clicks on `running` rows, page
  // reload mid-run) share a single in-flight poller.
  const pollIntervalRef = useRef(null);
  const pollingReviewIdRef = useRef(null);

  async function loadPastReviews() {
    try {
      const list = await api.listCodeReviews();
      setPastReviews(list || []);
    } catch {
      // Non-fatal — the form still works without the list.
    }
  }

  // Load councils and default to the seeded "Code Review Council" when present.
  useEffect(() => {
    (async () => {
      try {
        const list = await api.listCouncils();
        setCouncils(list);
        const preferred =
          list.find(c => c.template_slug === 'code-review') ||
          list.find(c => /code review/i.test(c.name || '')) ||
          list[0];
        setCouncilId(preferred?.id ?? null);
      } catch (err) {
        setError(userFacingError(err, 'Could not load your councils. Please try again.'));
      }
    })();
    loadPastReviews();
  }, []);

  // Load GitHub connection status; react to the OAuth redirect (?github=...).
  async function loadGithub(switchTab = false) {
    try {
      const status = await api.githubStatus();
      setGithub(status);
      if (status.connected) {
        loadRepos();
        if (switchTab) setTab('github');
      }
      return status;
    } catch {
      return null;
    }
  }

  async function loadRepos() {
    setReposLoading(true);
    try {
      const { repos: list = [] } = await api.githubRepos();
      setRepos(list);
    } catch {
      setRepos([]);
    } finally {
      setReposLoading(false);
    }
  }

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    const gh = params.get('github');
    if (gh === 'connected') {
      loadGithub(true);
      navigate('/app/code-review', { replace: true });
    } else if (gh === 'error') {
      setError('We couldn’t connect your GitHub account. Please try again.');
      navigate('/app/code-review', { replace: true });
      loadGithub();
    } else {
      loadGithub();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function connectGithub() {
    try {
      const { url } = await api.githubAuthorizeUrl();
      window.location.href = url;
    } catch (err) {
      setError(userFacingError(err, 'GitHub sign-in is unavailable right now.'));
    }
  }

  async function disconnectGithub() {
    try {
      await api.githubDisconnect();
    } catch { /* ignore */ }
    setGithub(g => ({ ...g, connected: false, login: null }));
    setRepos([]);
    setSelectedRepo('');
  }

  const canConnect =
    tab === 'url' ? gitUrl.trim().length > 0
    : tab === 'zip' ? !!zipFile
    : !!selectedRepo;

  const filteredRepos = repoFilter.trim()
    ? repos.filter(r => r.full_name?.toLowerCase().includes(repoFilter.trim().toLowerCase()))
    : repos;

  async function handleConnect(e) {
    e?.preventDefault?.();
    if (!canConnect || ingesting) return;
    setIngesting(true);
    setError(null);
    setResult(null);
    try {
      const summary = tab === 'url'
        ? await api.ingestRepoUrl(gitUrl.trim())
        : tab === 'zip'
        ? await api.ingestRepoZip(zipFile)
        : await api.ingestRepoGithub(selectedRepo);
      setIngest(summary);
    } catch (err) {
      setError(err?.message || 'Could not read that project. Please check the link or file.');
      setIngest(null);
    } finally {
      setIngesting(false);
    }
  }

  // Polling fallback: keep calling GET /api/code-reviews/:id until the
  // server-side background task lands a terminal status. Used when SSE
  // disconnects mid-run, and when a user clicks a `running` history row.
  function stopPolling() {
    if (pollIntervalRef.current) {
      clearInterval(pollIntervalRef.current);
      pollIntervalRef.current = null;
    }
    pollingReviewIdRef.current = null;
  }

  function applyTerminalDetail(detail) {
    if (detail.status === 'reviewed') {
      setResult({
        stage1: detail.stage1 || [],
        stage2: detail.stage2 || [],
        stage3: detail.stage3 || null,
        metadata: detail.metadata || null,
      });
      setRunning(false);
      fireReadyNotification('Your code review is ready');
      loadPastReviews();
      return true;
    }
    if (detail.status === 'failed') {
      setError(detail.error_message || 'The review failed. Please try again.');
      setRunning(false);
      loadPastReviews();
      return true;
    }
    return false;
  }

  function startPolling(reviewId) {
    if (pollingReviewIdRef.current === reviewId && pollIntervalRef.current) return;
    stopPolling();
    pollingReviewIdRef.current = reviewId;
    pollIntervalRef.current = setInterval(async () => {
      if (pollingReviewIdRef.current !== reviewId) return;
      try {
        const detail = await api.getCodeReview(reviewId);
        if (applyTerminalDetail(detail)) stopPolling();
      } catch {
        // Transient network blip — keep trying until we get a terminal status.
      }
    }, POLL_INTERVAL_MS);
  }

  async function handleRun() {
    if (!ingest || running) return;
    setRunning(true);
    setError(null);
    setResult(null);
    setProgress(0);
    setViewingPastId(null);
    setViewingPastStatus(null);
    let sawTerminalEvent = false;
    try {
      await api.runCodeReviewStream(
        ingest.id,
        { focus: focus.trim() || null, councilId, level },
        (type, event) => {
          if (type === 'review_complete') {
            sawTerminalEvent = true;
            setResult({
              stage1: event.stage1,
              stage2: event.stage2,
              stage3: event.stage3,
              metadata: event.metadata,
            });
            fireReadyNotification('Your code review is ready');
            loadPastReviews();
          } else if (type === 'error') {
            sawTerminalEvent = true;
            setError(event.message || 'The review failed. Please try again.');
            loadPastReviews();
          }
        },
      );
    } catch (err) {
      // 4xx (auth, billing, not-found) → surface directly. Network/stream
      // disconnects → let the poller take over and silently recover.
      const status = err?.status;
      if (status && status >= 400 && status < 500) {
        setError(err?.message || 'The review failed. Please try again.');
        setRunning(false);
        loadPastReviews();
        return;
      }
    }

    if (!sawTerminalEvent) {
      // SSE ended without a terminal event — the background task is still
      // running (or already done) on the server. Switch to polling.
      startPolling(ingest.id);
    } else {
      setRunning(false);
    }
  }

  // Stop the in-flight poller on unmount so we don't leak an interval
  // across navigations.
  useEffect(() => () => stopPolling(), []);

  // While a review is running, ease the progress bar asymptotically toward 95%.
  // The real terminal event snaps it to 100. Tuning: at ~0.012 per 500ms tick,
  // we reach ~50% in ~30s and ~90% in ~90s — roughly matching p50/p95 review
  // durations without ever looking stalled.
  useEffect(() => {
    if (!running) {
      // Snap to 100 once a result arrives, then quickly fade to 0 for next run.
      if (result) {
        setProgress(100);
        const t = setTimeout(() => setProgress(0), 600);
        return () => clearTimeout(t);
      }
      return;
    }
    const id = setInterval(() => {
      setProgress(p => (p < 95 ? p + (95 - p) * 0.012 : p));
    }, 500);
    return () => clearInterval(id);
  }, [running, result]);

  function resetProject() {
    stopPolling();
    setIngest(null);
    setResult(null);
    setError(null);
    setGitUrl('');
    setZipFile(null);
    setFocus('');
    setViewingPastId(null);
    setViewingPastStatus(null);
    setRunning(false);
  }

  async function openPastReview(id) {
    if (loadingPast) return;
    setLoadingPast(true);
    setError(null);
    try {
      const detail = await api.getCodeReview(id);
      setIngest({
        id: detail.id,
        title: detail.title,
        source: detail.source,
        repo_ref: detail.repo_ref,
        tree: detail.tree,
        file_count: detail.file_count,
        languages: detail.languages,
        truncated: detail.truncated,
      });
      setFocus(detail.focus || '');
      setLevel(detail.capability_level || 'medium');
      setViewingPastId(id);
      setViewingPastStatus(detail.status || 'reviewed');

      if (detail.status === 'reviewed') {
        setResult({
          stage1: detail.stage1 || [],
          stage2: detail.stage2 || [],
          stage3: detail.stage3 || null,
          metadata: detail.metadata || null,
        });
        setRunning(false);
      } else if (detail.status === 'failed') {
        setResult(null);
        setError(detail.error_message || 'This review failed. You can run it again.');
        setRunning(false);
      } else if (detail.status === 'running') {
        // Reattach to an in-flight run — drop straight into the polling fallback.
        setResult(null);
        setRunning(true);
        startPolling(detail.id);
      } else {
        // `ingested` — never run, or re-ingested. Let the user click Run.
        setResult(null);
        setRunning(false);
      }
    } catch (err) {
      setError(err?.message || 'Could not open that review.');
    } finally {
      setLoadingPast(false);
    }
  }

  function formatPastDate(iso) {
    if (!iso) return '';
    try {
      const d = new Date(iso);
      return d.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
    } catch {
      return '';
    }
  }

  // While any row is in flight, keep the history list in sync so the user
  // sees `running → reviewed/failed` transitions without manual refresh.
  const hasRunningRow = pastReviews.some(r => r.status === 'running');
  useEffect(() => {
    if (!hasRunningRow) return undefined;
    const t = setInterval(loadPastReviews, LIST_REFRESH_INTERVAL_MS);
    return () => clearInterval(t);
  }, [hasRunningRow]);

  return (
    <div className="cr-page">
      <div className="cr-inner">
        <header className="cr-head">
          <h1 className="cr-title">Code Review</h1>
          <p className="cr-sub">
            Connect a repository and let a council of AI models review your whole
            codebase — architecture, security, quality — then a chairman writes one
            clear report.
          </p>
        </header>

        {/* Past reviews — clickable list of completed runs. */}
        {pastReviews.length > 0 && (
          <section className="cr-past">
            <div className="cr-past-head">
              <h2 className="cr-h2 cr-past-title">Recent reviews</h2>
              {viewingPastId && (
                <button type="button" data-testid="code-review-start-new" className="cr-link" onClick={resetProject}>
                  Start a new review
                </button>
              )}
            </div>
            <div className="cr-past-list" role="list">
              {pastReviews.map(r => {
                const active = r.id === viewingPastId;
                const status = r.status || 'reviewed';
                const failedHint = status === 'failed' && r.error_message
                  ? r.error_message.slice(0, 240)
                  : undefined;
                return (
                  <button
                    key={r.id}
                    type="button"
                    data-testid="code-review-past-card"
                    className={`cr-past-card cr-past-card-${status} ${active ? 'active' : ''}`}
                    onClick={() => openPastReview(r.id)}
                    disabled={loadingPast}
                    title={failedHint}
                  >
                    <div className="cr-past-card-title">{r.title || r.repo_ref}</div>
                    <div className="cr-past-card-meta">
                      {formatPastDate(r.created_at)}
                      {r.file_count != null && r.file_count > 0 ? ` · ${r.file_count} files` : ''}
                      {r.capability_level ? ` · ${r.capability_level}` : ''}
                    </div>
                    {status === 'running' && (
                      <div className="cr-past-card-status cr-past-card-status-running">
                        <span className="cr-past-card-spinner" aria-hidden="true" />
                        In progress…
                      </div>
                    )}
                    {status === 'failed' && (
                      <div className="cr-past-card-status cr-past-card-status-failed">
                        Failed — click to retry
                      </div>
                    )}
                    {status === 'reviewed' && r.languages?.length > 0 && (
                      <div className="cr-past-card-langs">{r.languages.slice(0, 3).join(', ')}</div>
                    )}
                  </button>
                );
              })}
            </div>
          </section>
        )}

        {/* 1. Council */}
        {!viewingPastId && (
        <section className="cr-block">
          <h2 className="cr-h2">Select your Code Review Council</h2>
          <p className="cr-help">Choose which panel of models reviews your code. Templates and your own councils both work.</p>
          <CouncilSelector
            councils={councils}
            activeCouncilId={councilId}
            onSelect={setCouncilId}
          />
        </section>
        )}

        {/* 2. Capability level */}
        {!viewingPastId && (
        <section className="cr-block">
          <h2 className="cr-h2">Review depth</h2>
          <p className="cr-help">How deep should the review go? Higher is more thorough, but a bit slower and pricier.</p>
          <div className="cr-levels" role="group" aria-label="Review depth">
            {LEVELS.map(l => (
              <button
                key={l.id}
                type="button"
                data-testid="code-review-level"
                className={`cr-level ${level === l.id ? 'active' : ''}`}
                onClick={() => setLevel(l.id)}
                aria-pressed={level === l.id}
              >
                <span className="cr-level-label">{l.label}</span>
                <span className="cr-level-note">{l.note}</span>
              </button>
            ))}
          </div>
        </section>
        )}

        {/* 3. Connect code (mandatory) */}
        <section className="cr-block">
          <h2 className="cr-h2">Connect your code <span className="cr-req">*</span></h2>
          <p className="cr-help">Public repositories for now — private repos and GitHub sign-in are coming soon.</p>

          {!ingest && (
            <form className="cr-connect" onSubmit={handleConnect}>
              <div className="cr-tabs">
                <button type="button" data-testid="code-review-tab-url" className={`cr-tab ${tab === 'url' ? 'active' : ''}`} onClick={() => setTab('url')}>
                  Paste repo link
                </button>
                <button type="button" data-testid="code-review-tab-zip" className={`cr-tab ${tab === 'zip' ? 'active' : ''}`} onClick={() => setTab('zip')}>
                  Upload a .zip
                </button>
                {github.configured && (
                  <button type="button" data-testid="code-review-tab-github" className={`cr-tab ${tab === 'github' ? 'active' : ''}`} onClick={() => setTab('github')}>
                    From GitHub
                  </button>
                )}
              </div>

              {tab === 'url' && (
                <input
                  data-testid="code-review-url-input"
                  type="url"
                  className="cr-input"
                  placeholder="https://github.com/you/your-repo"
                  value={gitUrl}
                  onChange={e => setGitUrl(e.target.value)}
                />
              )}

              {tab === 'zip' && (
                <label className="cr-drop">
                  <input
                    data-testid="code-review-zip-input"
                    type="file"
                    accept=".zip"
                    onChange={e => setZipFile(e.target.files?.[0] || null)}
                  />
                  <span>{zipFile ? zipFile.name : 'Choose a .zip of your project (max 50 MB)'}</span>
                </label>
              )}

              {tab === 'github' && (
                !github.connected ? (
                  <div className="cr-gh-connect">
                    <p className="cr-help" style={{ margin: '0 0 10px' }}>
                      Install the LLM Fusion GitHub App to review your private repositories.
                      You choose exactly which repos to share, and we only request
                      <strong> read-only</strong> access to their code.
                    </p>
                    <button type="button" data-testid="code-review-github-connect" className="cr-btn cr-btn-secondary" onClick={connectGithub}>
                      Connect GitHub
                    </button>
                  </div>
                ) : (
                  <div className="cr-gh">
                    <div className="cr-gh-head">
                      <span>Connected as <strong>@{github.login}</strong></span>
                      <button type="button" data-testid="code-review-github-disconnect" className="cr-link" onClick={disconnectGithub}>Disconnect</button>
                    </div>
                    <input
                      data-testid="code-review-repo-filter"
                      type="text"
                      className="cr-input"
                      placeholder="Search your repositories…"
                      value={repoFilter}
                      onChange={e => setRepoFilter(e.target.value)}
                    />
                    <div className="cr-repo-list">
                      {reposLoading && <div className="cr-repo-empty">Loading your repositories…</div>}
                      {!reposLoading && filteredRepos.length === 0 && (
                        <div className="cr-repo-empty">No repositories found.</div>
                      )}
                      {!reposLoading && filteredRepos.map(r => (
                        <button
                          type="button"
                          key={r.full_name}
                          data-testid="code-review-repo"
                          className={`cr-repo ${selectedRepo === r.full_name ? 'active' : ''}`}
                          onClick={() => setSelectedRepo(r.full_name)}
                        >
                          <span className="cr-repo-name">{r.full_name}</span>
                          {r.private && <span className="cr-repo-badge">private</span>}
                          {r.language && <span className="cr-repo-lang">{r.language}</span>}
                        </button>
                      ))}
                    </div>
                  </div>
                )
              )}

              {!(tab === 'github' && !github.connected) && (
                <button type="submit" data-testid="code-review-connect-submit" className="cr-btn cr-btn-secondary" disabled={!canConnect || ingesting}>
                  {ingesting ? 'Reading your code…' : 'Connect'}
                </button>
              )}
            </form>
          )}

          {ingest && (
            <div className="cr-summary">
              <div className="cr-summary-head">
                <div>
                  <div className="cr-summary-title">{ingest.title || ingest.repo_ref}</div>
                  <div className="cr-summary-meta">
                    {ingest.file_count} files reviewed
                    {ingest.languages?.length ? ` · ${ingest.languages.join(', ')}` : ''}
                  </div>
                </div>
                <button type="button" data-testid="code-review-change" className="cr-link" onClick={resetProject}>Change</button>
              </div>
              {ingest.truncated && (
                <div className="cr-banner">
                  Large project — we’ll review the most important {ingest.file_count} files.
                </div>
              )}
              {ingest.tree && (
                <details className="cr-tree">
                  <summary>View file tree</summary>
                  <pre>{ingest.tree}</pre>
                </details>
              )}
            </div>
          )}
        </section>

        {/* 4. Focus (optional) */}
        {!viewingPastId && (
        <section className="cr-block">
          <h2 className="cr-h2">What should we focus on?</h2>
          <p className="cr-help">Optional — e.g. “Check the architecture and security.” Leave blank for a full review.</p>
          <textarea
            data-testid="code-review-focus-input"
            className="cr-textarea"
            rows={3}
            value={focus}
            onChange={e => setFocus(e.target.value)}
            placeholder="Leave blank for a complete review of the whole codebase."
          />
        </section>
        )}

        {error && <div className="cr-error">{error}</div>}

        {/* 5. Run / past-review actions */}
        <div className="cr-actions">
          {(!viewingPastId || viewingPastStatus === 'failed') && (
            <button
              type="button"
              data-testid="code-review-run"
              className={`cr-btn cr-btn-primary cr-btn-progress ${running ? 'cr-btn-progress-active' : ''}`}
              onClick={handleRun}
              disabled={!ingest || running}
              title={!ingest ? 'Connect your code first' : ''}
              aria-busy={running}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={running ? Math.round(progress) : undefined}
            >
              <span
                className="cr-btn-progress-fill"
                style={{ width: running ? `${progress}%` : '0%' }}
                aria-hidden="true"
              />
              <span className="cr-btn-progress-label">
                {running
                  ? `Reviewing your code… ${Math.round(progress)}%`
                  : viewingPastStatus === 'failed' ? 'Run again' : 'Run review'}
              </span>
            </button>
          )}
        </div>

        {running && !result && (
          <div className="cr-working">
            <p>The council is reading your codebase and writing independent reviews. This can take a few minutes.</p>
            <NotificationOptIn />
          </div>
        )}

        {/* Results */}
        {result?.stage3 && (
          <div className="cr-results">
            <Stage3
              finalResponse={result.stage3}
              onDownload={ingest ? () => api.exportCodeReview(ingest.id) : undefined}
            />
            <Stage1 responses={result.stage1} />
            <Stage2
              rankings={result.stage2}
              labelToModel={result.metadata?.label_to_model}
              aggregateRankings={result.metadata?.aggregate_rankings}
            />
          </div>
        )}
      </div>
    </div>
  );
}
