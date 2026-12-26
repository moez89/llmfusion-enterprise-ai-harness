import { useState, useEffect } from 'react';
import MarketingChrome from '../components/MarketingChrome';
import { useScrollReveal } from '../lib/useScrollReveal';
import './BenchmarksPage.css';
import './DevelopersPage.css';

const API_BASE = 'https://api.llmfusion.app';

function EndpointCard({ method, path, desc, request, response, children }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="dev-endpoint">
      <button className="dev-endpoint-header" onClick={() => setOpen(o => !o)} aria-expanded={open} data-testid="developers-endpoint-toggle">
        <div className="dev-endpoint-left">
          <span className={`dev-method dev-method-${method.toLowerCase()}`}>{method}</span>
          <code className="dev-path">{path}</code>
        </div>
        <span className="dev-endpoint-desc">{desc}</span>
        <span className={`dev-chevron ${open ? 'open' : ''}`}>&#9660;</span>
      </button>
      {open && (
        <div className="dev-endpoint-body">
          {request && (
            <div className="dev-schema-block">
              <h4>Request Body</h4>
              <pre className="dev-code"><code>{request}</code></pre>
            </div>
          )}
          {response && (
            <div className="dev-schema-block">
              <h4>Response</h4>
              <pre className="dev-code"><code>{response}</code></pre>
            </div>
          )}
          {children}
        </div>
      )}
    </div>
  );
}

function CodeTabs({ samples }) {
  const langs = Object.keys(samples);
  const [active, setActive] = useState(langs[0]);
  return (
    <div className="dev-code-panel">
      <div className="dev-code-tabs">
        {langs.map(l => (
          <button key={l} className={`dev-code-tab ${active === l ? 'active' : ''}`} onClick={() => setActive(l)} data-testid="developers-code-tab">{l}</button>
        ))}
      </div>
      <pre className="dev-code"><code>{samples[active]}</code></pre>
    </div>
  );
}

export default function DevelopersPage() {
  useScrollReveal();
  const [activeNav, setActiveNav] = useState('authentication');

  useEffect(() => {
    const sections = document.querySelectorAll('.dev-content > section[id]');
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            setActiveNav(entry.target.id);
            break;
          }
        }
      },
      { rootMargin: '-80px 0px -60% 0px' }
    );
    sections.forEach(s => observer.observe(s));
    return () => observer.disconnect();
  }, []);

  return (
    <MarketingChrome theme="light">
      <section className="bm-hero dev-hero">
        <div className="bm-wrap-narrow">
          <p className="bm-eyebrow">DEVELOPER DOCUMENTATION</p>
          <h1 className="bm-h1">Build with <em>multi-model intelligence.</em></h1>
          <p className="bm-lead">
            Integrate the full 3-stage deliberation system into your applications via REST API or MCP server.
          </p>
        </div>
      </section>

      <div className="dev-layout">
        <nav className="dev-sidebar">
          <div className="dev-sidebar-inner">
            <a href="#authentication" className={activeNav === 'authentication' ? 'active' : ''} data-testid="developers-nav-authentication">Authentication</a>
            <div className="dev-sidebar-group">REST API</div>
            <a href="#query" className={activeNav === 'query' ? 'active' : ''} data-testid="developers-nav-query">Query</a>
            <a href="#councils" className={activeNav === 'councils' ? 'active' : ''} data-testid="developers-nav-councils">Councils</a>
            <a href="#models" className={activeNav === 'models' ? 'active' : ''} data-testid="developers-nav-models">Models</a>
            <a href="#conversations" className={activeNav === 'conversations' ? 'active' : ''} data-testid="developers-nav-conversations">Conversations</a>
            <a href="#account" className={activeNav === 'account' ? 'active' : ''} data-testid="developers-nav-account">Account</a>
            <div className="dev-sidebar-group">Integration</div>
            <a href="#mcp" className={activeNav === 'mcp' ? 'active' : ''} data-testid="developers-nav-mcp">MCP Server</a>
            <a href="#errors" className={activeNav === 'errors' ? 'active' : ''} data-testid="developers-nav-errors">Error Codes</a>
          </div>
        </nav>

        <div className="dev-content">
          {/* ── Authentication ─────────────────────────────────────────── */}
          <section id="authentication">
            <h2>Authentication</h2>
            <p>
              All API requests require authentication via an API key. Create one in your{' '}
              <a href="/app/settings">Settings page</a> under "API Keys".
            </p>
            <p>
              Pass your key as a Bearer token in the <code>Authorization</code> header:
            </p>
            <pre className="dev-code"><code>Authorization: Bearer lc_YOUR_API_KEY</code></pre>
            <p>
              API keys use the <code>lc_</code> prefix. The key value is shown once at creation — store it securely.
              You can create up to 10 keys and revoke them at any time.
            </p>
            <div className="dev-callout">
              <strong>Base URL:</strong> <code>{API_BASE}/api/v1/</code>
            </div>
          </section>

          {/* ── Query ──────────────────────────────────────────────────── */}
          <section id="query">
            <h2>Query</h2>
            <p>Run a question through the LLM Fusion deliberation system in a single call.</p>
            <EndpointCard
              method="POST"
              path="/api/v1/query"
              desc="Run a full 3-stage council deliberation"
              request={`{
  "question": "string (required)",
  "council_id": "string (optional — UUID or template slug)"
}`}
              response={`{
  "conversation_id": "uuid",
  "question": "your question",
  "stage1": [
    { "model": "openai/gpt-5.1", "content": "..." },
    { "model": "anthropic/claude-sonnet-4.5", "content": "..." }
  ],
  "stage2": [
    { "model": "openai/gpt-5.1", "raw_text": "...", "parsed_ranking": ["Response C", "Response A", "Response B"] }
  ],
  "stage3": { "model": "google/gemini-3.1-pro-preview", "response": "..." },
  "metadata": {
    "label_to_model": { "Response A": "openai/gpt-5.1", ... },
    "aggregate_rankings": [
      { "model": "anthropic/claude-sonnet-4.5", "average_rank": 1.5, "rankings_count": 3 }
    ]
  }
}`}
            >
              <h4>Code Examples</h4>
              <CodeTabs samples={{
                Python: `import requests

resp = requests.post(
    "${API_BASE}/api/v1/query",
    headers={"Authorization": "Bearer lc_YOUR_KEY"},
    json={
        "question": "What is the best sorting algorithm?",
        "council_id": "reasoning"
    }
)
data = resp.json()
print(data["stage3"]["response"])`,
                TypeScript: `const res = await fetch("${API_BASE}/api/v1/query", {
  method: "POST",
  headers: {
    "Authorization": "Bearer lc_YOUR_KEY",
    "Content-Type": "application/json",
  },
  body: JSON.stringify({
    question: "What is the best sorting algorithm?",
    council_id: "reasoning",
  }),
});
const data = await res.json();
console.log(data.stage3.response);`,
                cURL: `curl -X POST ${API_BASE}/api/v1/query \\
  -H "Authorization: Bearer lc_YOUR_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"question":"What is the best sorting algorithm?","council_id":"reasoning"}'`,
              }} />
              <div className="dev-callout">
                <strong>Council resolution:</strong> If <code>council_id</code> is omitted, the system uses your default
                council, or falls back to the General Council template. You can pass a UUID or a template slug
                (e.g. <code>"reasoning"</code>, <code>"coders"</code>, <code>"general"</code>).
              </div>
            </EndpointCard>
          </section>

          {/* ── Councils ───────────────────────────────────────────────── */}
          <section id="councils">
            <h2>Councils</h2>
            <p>Manage your custom councils and browse templates. Each council defines a group of LLM members and a chairman that synthesizes the final answer.</p>

            <EndpointCard
              method="GET"
              path="/api/v1/councils"
              desc="List all councils (custom + templates)"
              response={`[
  {
    "id": "uuid",
    "name": "My Research Team",
    "description": "Custom council for research",
    "member_models": ["openai/gpt-5.1", "anthropic/claude-sonnet-4.5"],
    "chairman_model": "google/gemini-3.1-pro-preview",
    "is_template": false,
    "template_slug": null,
    "is_owner": true
  }
]`}
            />

            <EndpointCard
              method="GET"
              path="/api/v1/councils/{council_id}"
              desc="Get a single council by ID"
              response={`{
  "id": "uuid",
  "name": "Reasoning",
  "member_models": [...],
  "chairman_model": "...",
  "is_template": true,
  "template_slug": "reasoning",
  "is_owner": false
}`}
            />

            <EndpointCard
              method="POST"
              path="/api/v1/councils"
              desc="Create a custom council"
              request={`{
  "name": "string (required, max 100 chars)",
  "member_models": ["model_id", ...] (required, 1-12 models),
  "chairman_model": "model_id" (required, must NOT be in members),
  "description": "string (optional)"
}`}
              response={`{
  "id": "uuid",
  "name": "My Council",
  "member_models": [...],
  "chairman_model": "...",
  "is_template": false,
  "is_owner": true
}`}
            >
              <CodeTabs samples={{
                Python: `resp = requests.post(
    "${API_BASE}/api/v1/councils",
    headers={"Authorization": "Bearer lc_YOUR_KEY"},
    json={
        "name": "My Research Team",
        "member_models": [
            "openai/gpt-5.1",
            "anthropic/claude-sonnet-4.5",
            "x-ai/grok-4.3"
        ],
        "chairman_model": "google/gemini-3.1-pro-preview"
    }
)
print(resp.json()["id"])`,
                cURL: `curl -X POST ${API_BASE}/api/v1/councils \\
  -H "Authorization: Bearer lc_YOUR_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"name":"My Research Team","member_models":["openai/gpt-5.1","anthropic/claude-sonnet-4.5"],"chairman_model":"google/gemini-3.1-pro-preview"}'`,
              }} />
            </EndpointCard>

            <EndpointCard
              method="PUT"
              path="/api/v1/councils/{council_id}"
              desc="Update a custom council"
              request={`{
  "name": "string (optional)",
  "description": "string (optional)",
  "member_models": ["model_id", ...] (optional),
  "chairman_model": "model_id" (optional)
}`}
              response={`{ "id": "uuid", "name": "...", ... }`}
            />

            <EndpointCard
              method="DELETE"
              path="/api/v1/councils/{council_id}"
              desc="Delete a custom council"
              response="204 No Content"
            />
          </section>

          {/* ── Models ─────────────────────────────────────────────────── */}
          <section id="models">
            <h2>Models</h2>
            <p>Browse the full catalogue of available LLM models from OpenRouter.</p>

            <EndpointCard
              method="GET"
              path="/api/v1/models"
              desc="List all available models"
              response={`{
  "models": [
    {
      "id": "openai/gpt-5.1",
      "name": "GPT-5.1",
      "context_length": 128000,
      "pricing": { "prompt": "0.000005", "completion": "0.000015" },
      "supports_images": true
    },
    ...
  ]
}`}
            />
          </section>

          {/* ── Conversations ──────────────────────────────────────────── */}
          <section id="conversations">
            <h2>Conversations</h2>
            <p>Retrieve and export past council conversations.</p>

            <EndpointCard
              method="GET"
              path="/api/v1/conversations"
              desc="List all conversations"
              response={`[
  {
    "id": "uuid",
    "created_at": "2026-06-07T12:00:00",
    "title": "Best sorting algorithm",
    "message_count": 2,
    "council_id": "uuid",
    "council_name": "Reasoning",
    "folder_id": null
  }
]`}
            />

            <EndpointCard
              method="GET"
              path="/api/v1/conversations/{conversation_id}"
              desc="Get full conversation with all messages and stages"
              response={`{
  "id": "uuid",
  "created_at": "2026-06-07T12:00:00",
  "title": "Best sorting algorithm",
  "council_name": "Reasoning",
  "member_count": 4,
  "messages": [
    { "role": "user", "content": "What is the best sorting algorithm?" },
    {
      "role": "assistant",
      "stage1": [...],
      "stage2": [...],
      "stage3": { "model": "...", "response": "..." },
      "metadata": { ... },
      "status": "complete"
    }
  ]
}`}
            />

            <EndpointCard
              method="GET"
              path="/api/v1/conversations/{conversation_id}/export"
              desc="Download conversation as Markdown"
              response="Content-Type: text/markdown (file download)"
            />
          </section>

          {/* ── Account ────────────────────────────────────────────────── */}
          <section id="account">
            <h2>Account</h2>
            <p>Check your profile, credit balance, and usage history.</p>

            <EndpointCard
              method="GET"
              path="/api/v1/me"
              desc="Get your profile"
              response={`{
  "id": "uuid",
  "email": "you@example.com",
  "display_name": "Your Name",
  "email_verified": true,
  "default_council_id": "uuid",
  "referral_code": "abc123"
}`}
            />

            <EndpointCard
              method="GET"
              path="/api/v1/credits"
              desc="Check your credit balance (1 credit = 1¢, so balance_cents equals your credit count)"
              response={`{
  "balance_cents": 500,
  "balance_credits": 500
}`}
            >
              <CodeTabs samples={{
                Python: `resp = requests.get(
    "${API_BASE}/api/v1/credits",
    headers={"Authorization": "Bearer lc_YOUR_KEY"}
)
credits = resp.json()["balance_credits"]
print(f"Balance: {credits:,} credits")`,
                cURL: `curl ${API_BASE}/api/v1/credits \\
  -H "Authorization: Bearer lc_YOUR_KEY"`,
              }} />
            </EndpointCard>

            <EndpointCard
              method="GET"
              path="/api/v1/usage"
              desc="Get recent queries and credit transactions"
              response={`{
  "queries": [
    {
      "id": "uuid",
      "created_at": "2026-06-07T12:00:00",
      "models_used": ["openai/gpt-5.1", "anthropic/claude-sonnet-4.5"],
      "total_cost_cents": 12,
      "source": "api"
    }
  ],
  "transactions": [
    {
      "id": "uuid",
      "created_at": "2026-06-07T12:00:00",
      "amount_cents": 500,
      "description": "Welcome credit"
    }
  ]
}`}
            />
          </section>

          {/* ── MCP ────────────────────────────────────────────────────── */}
          <section id="mcp">
            <h2>MCP Server</h2>
            <p>
              LLM Fusion is available as an <a href="https://modelcontextprotocol.io" target="_blank" rel="noopener">MCP (Model Context Protocol)</a> server,
              allowing AI agents like Claude, Cursor, and other MCP-compatible clients to access the council directly.
            </p>

            <h3>Connection</h3>
            <div className="dev-callout">
              <strong>SSE URL:</strong> <code>{API_BASE}/mcp/sse</code><br />
              <strong>Auth:</strong> <code>Authorization: Bearer lc_YOUR_KEY</code>
            </div>

            <h3>Client Configuration</h3>
            <p>Add this to your MCP client configuration (Claude Desktop, Cursor, etc.):</p>
            <pre className="dev-code"><code>{`{
  "mcpServers": {
    "llm-fusion": {
      "url": "${API_BASE}/mcp/sse",
      "headers": {
        "Authorization": "Bearer lc_YOUR_KEY"
      }
    }
  }
}`}</code></pre>

            <h3>Available Tools</h3>
            <div className="dev-tools-grid">
              <div className="dev-tool-card">
                <code className="dev-tool-name">query_council</code>
                <p>Run a question through the 3-stage deliberation system. Returns rankings and a synthesized answer.</p>
                <div className="dev-tool-params">
                  <span><code>question</code> (required)</span>
                  <span><code>council_id</code> (optional — UUID or slug)</span>
                </div>
              </div>
              <div className="dev-tool-card">
                <code className="dev-tool-name">list_councils</code>
                <p>List all your custom councils and available templates with their member models.</p>
              </div>
              <div className="dev-tool-card">
                <code className="dev-tool-name">create_council</code>
                <p>Create a new custom council with your chosen member models and chairman.</p>
                <div className="dev-tool-params">
                  <span><code>name</code>, <code>member_models</code>, <code>chairman_model</code> (required)</span>
                  <span><code>description</code> (optional)</span>
                </div>
              </div>
              <div className="dev-tool-card">
                <code className="dev-tool-name">update_council</code>
                <p>Update an existing council's name, models, or description.</p>
                <div className="dev-tool-params">
                  <span><code>council_id</code> (required)</span>
                  <span><code>name</code>, <code>member_models</code>, <code>chairman_model</code>, <code>description</code> (optional)</span>
                </div>
              </div>
              <div className="dev-tool-card">
                <code className="dev-tool-name">delete_council</code>
                <p>Delete a custom council. You must keep at least one.</p>
                <div className="dev-tool-params"><span><code>council_id</code> (required)</span></div>
              </div>
              <div className="dev-tool-card">
                <code className="dev-tool-name">list_models</code>
                <p>Browse all available LLM models from the OpenRouter catalogue.</p>
              </div>
              <div className="dev-tool-card">
                <code className="dev-tool-name">list_conversations</code>
                <p>List your recent conversations with titles and message counts.</p>
              </div>
              <div className="dev-tool-card">
                <code className="dev-tool-name">get_conversation</code>
                <p>Get the full content of a conversation including council responses.</p>
                <div className="dev-tool-params"><span><code>conversation_id</code> (required)</span></div>
              </div>
              <div className="dev-tool-card">
                <code className="dev-tool-name">get_query_detail</code>
                <p>Retrieve metadata for a past query log entry (models used, cost, source).</p>
                <div className="dev-tool-params"><span><code>query_id</code> (required)</span></div>
              </div>
              <div className="dev-tool-card">
                <code className="dev-tool-name">check_credits</code>
                <p>Check your current credit balance.</p>
              </div>
              <div className="dev-tool-card">
                <code className="dev-tool-name">get_usage</code>
                <p>Get your recent query history and credit transactions.</p>
              </div>
            </div>
          </section>

          {/* ── Errors ─────────────────────────────────────────────────── */}
          <section id="errors">
            <h2>Error Codes</h2>
            <p>All errors return a JSON body with a <code>detail</code> field.</p>
            <pre className="dev-code"><code>{`{ "detail": "Human-readable error message" }`}</code></pre>
            <table className="dev-error-table">
              <thead>
                <tr><th>Status</th><th>Meaning</th><th>Common Causes</th></tr>
              </thead>
              <tbody>
                <tr><td><code>400</code></td><td>Bad Request</td><td>Invalid input, validation errors, duplicate models</td></tr>
                <tr><td><code>401</code></td><td>Unauthorized</td><td>Missing or invalid API key / token</td></tr>
                <tr><td><code>402</code></td><td>Payment Required</td><td>Insufficient credits — top up your balance</td></tr>
                <tr><td><code>403</code></td><td>Forbidden</td><td>Accessing another user's resource</td></tr>
                <tr><td><code>404</code></td><td>Not Found</td><td>Council, conversation, or query not found</td></tr>
                <tr><td><code>422</code></td><td>Unprocessable Entity</td><td>Empty question, invalid field values</td></tr>
                <tr><td><code>429</code></td><td>Too Many Requests</td><td>Rate limit exceeded</td></tr>
                <tr><td><code>500</code></td><td>Internal Server Error</td><td>Unexpected server error</td></tr>
              </tbody>
            </table>
          </section>
        </div>
      </div>
    </MarketingChrome>
  );
}
