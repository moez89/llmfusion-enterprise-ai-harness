import { useState } from 'react';
import ApiKeyManager from '../components/settings/ApiKeyManager';
import './ApiDocsPage.css';

const API_BASE = 'https://api.llmfusion.app';

const SECTIONS = [
  { id: 'overview', label: 'Overview' },
  { id: 'auth', label: 'Authentication' },
  { id: 'rest', label: 'REST API' },
  { id: 'mcp', label: 'MCP Server' },
  { id: 'errors', label: 'Error Codes' },
];

function CodeBlock({ children }) {
  return <pre className="apidocs-code"><code>{children}</code></pre>;
}

function Endpoint({ method, path, desc, children }) {
  return (
    <div className="apidocs-endpoint">
      <div className="apidocs-endpoint-header">
        <span className={`apidocs-method apidocs-method-${method.toLowerCase()}`}>{method}</span>
        <code className="apidocs-path">{path}</code>
        <span className="apidocs-endpoint-desc">{desc}</span>
      </div>
      {children && <div className="apidocs-endpoint-body">{children}</div>}
    </div>
  );
}

export default function ApiDocsPage() {
  const [activeSection, setActiveSection] = useState('overview');

  const scrollTo = (id) => {
    setActiveSection(id);
    const el = document.getElementById(id);
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  return (
    <div className="apidocs-page">
      <header className="apidocs-header">
        <div className="apidocs-header-text">
          <h2>Developer Docs</h2>
          <p>
            Build with the full 3-stage council deliberation via REST API or MCP. Download the
            full reference, or browse it inline below.
          </p>
        </div>
        <div className="apidocs-header-actions">
          <a
            data-testid="api-keys-download-md"
            className="cr-btn cr-btn-primary apidocs-download-btn"
            href="/docs/llm-fusion-api.md"
            download="llm-fusion-api.md"
          >
            Download .md
          </a>
          <a
            data-testid="api-keys-download-txt"
            className="cr-btn cr-btn-primary apidocs-download-btn apidocs-download-btn-alt"
            href="/docs/llm-fusion-api.txt"
            download="llm-fusion-api.txt"
          >
            Download .txt
          </a>
        </div>
      </header>

      <nav className="apidocs-nav">
        {SECTIONS.map(s => (
          <button
            key={s.id}
            data-testid="api-keys-nav-item"
            className={`apidocs-nav-item ${activeSection === s.id ? 'active' : ''}`}
            onClick={() => scrollTo(s.id)}
          >
            {s.label}
          </button>
        ))}
      </nav>

      <section id="overview" className="apidocs-section">
        <h3>Your API Keys</h3>
        <ApiKeyManager />
      </section>

      <section id="auth" className="apidocs-section">
        <h3>Authentication</h3>
        <p>
          All API requests require an API key. Create one above. Keys start with{' '}
          <code>lc_</code> and the raw value is shown <strong>once</strong> at creation — store
          it securely. You can create up to 10 keys and revoke them at any time.
        </p>
        <p>Pass your key as a Bearer token in the <code>Authorization</code> header:</p>
        <CodeBlock>{`Authorization: Bearer lc_YOUR_API_KEY`}</CodeBlock>
        <div className="apidocs-callout">
          <strong>Base URL:</strong> <code>{API_BASE}/api/v1/</code>
        </div>
      </section>

      <section id="rest" className="apidocs-section">
        <h3>REST API</h3>

        <h4>Query</h4>
        <Endpoint method="POST" path="/api/v1/query" desc="Run a full 3-stage council deliberation">
          <p><strong>Request</strong></p>
          <CodeBlock>{`{
  "question": "string (required)",
  "council_id": "string (optional — UUID or template slug)"
}`}</CodeBlock>
          <p><strong>Response</strong></p>
          <CodeBlock>{`{
  "conversation_id": "uuid",
  "stage1": [{ "model": "openai/gpt-5.1", "content": "..." }],
  "stage2": [{ "model": "...", "raw_text": "...", "parsed_ranking": [...] }],
  "stage3": { "model": "...", "response": "..." },
  "metadata": { "label_to_model": {...}, "aggregate_rankings": [...] }
}`}</CodeBlock>
          <p><strong>Example (cURL)</strong></p>
          <CodeBlock>{`curl -X POST ${API_BASE}/api/v1/query \\
  -H "Authorization: Bearer lc_YOUR_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"question":"What is the best sorting algorithm?","council_id":"reasoning"}'`}</CodeBlock>
        </Endpoint>

        <h4>Councils</h4>
        <Endpoint method="GET" path="/api/v1/councils" desc="List all councils (custom + templates)" />
        <Endpoint method="GET" path="/api/v1/councils/{council_id}" desc="Get a single council" />
        <Endpoint method="POST" path="/api/v1/councils" desc="Create a custom council">
          <p><strong>Request</strong></p>
          <CodeBlock>{`{
  "name": "string (required, max 100 chars)",
  "member_models": ["model_id"],  // 1-12 models
  "chairman_model": "model_id",   // must NOT be in member_models
  "description": "string (optional)"
}`}</CodeBlock>
        </Endpoint>
        <Endpoint method="PUT" path="/api/v1/councils/{council_id}" desc="Update a custom council" />
        <Endpoint method="DELETE" path="/api/v1/councils/{council_id}" desc="Delete a custom council" />

        <h4>Models</h4>
        <Endpoint method="GET" path="/api/v1/models" desc="List all available LLM models" />

        <h4>Conversations</h4>
        <Endpoint method="GET" path="/api/v1/conversations" desc="List your conversations" />
        <Endpoint method="GET" path="/api/v1/conversations/{id}" desc="Get full conversation with all stages" />
        <Endpoint method="GET" path="/api/v1/conversations/{id}/export" desc="Download a conversation as Markdown" />

        <h4>Account</h4>
        <Endpoint method="GET" path="/api/v1/me" desc="Get your profile" />
        <Endpoint method="GET" path="/api/v1/credits" desc="Check credit balance (1 credit = 1¢)" />
        <Endpoint method="GET" path="/api/v1/usage" desc="Recent queries and credit transactions" />
      </section>

      <section id="mcp" className="apidocs-section">
        <h3>MCP Server</h3>
        <p>
          LLM Fusion is available as an{' '}
          <a href="https://modelcontextprotocol.io" target="_blank" rel="noopener noreferrer">
            MCP (Model Context Protocol)
          </a>{' '}
          server, so Claude Desktop, Cursor, and any MCP-compatible client can call the council
          directly.
        </p>

        <div className="apidocs-callout">
          <strong>SSE URL:</strong> <code>{API_BASE}/mcp/sse</code><br />
          <strong>Auth:</strong> <code>Authorization: Bearer lc_YOUR_KEY</code>
        </div>

        <h4>Client configuration</h4>
        <p>Add this to your MCP client config (e.g. Claude Desktop, Cursor):</p>
        <CodeBlock>{`{
  "mcpServers": {
    "llm-fusion": {
      "url": "${API_BASE}/mcp/sse",
      "headers": {
        "Authorization": "Bearer lc_YOUR_KEY"
      }
    }
  }
}`}</CodeBlock>

        <h4>Available tools</h4>
        <div className="apidocs-tools-grid">
          <div className="apidocs-tool-card">
            <code>query_council</code>
            <p>Run a question through the 3-stage deliberation system.</p>
          </div>
          <div className="apidocs-tool-card">
            <code>list_councils</code>
            <p>List all custom councils and templates.</p>
          </div>
          <div className="apidocs-tool-card">
            <code>create_council</code>
            <p>Create a new custom council.</p>
          </div>
          <div className="apidocs-tool-card">
            <code>update_council</code>
            <p>Update an existing council.</p>
          </div>
          <div className="apidocs-tool-card">
            <code>delete_council</code>
            <p>Delete a custom council.</p>
          </div>
          <div className="apidocs-tool-card">
            <code>list_models</code>
            <p>Browse the LLM catalogue.</p>
          </div>
          <div className="apidocs-tool-card">
            <code>list_conversations</code>
            <p>List your recent conversations.</p>
          </div>
          <div className="apidocs-tool-card">
            <code>get_conversation</code>
            <p>Get the full content of a conversation.</p>
          </div>
          <div className="apidocs-tool-card">
            <code>get_query_detail</code>
            <p>Metadata for a past query log entry.</p>
          </div>
          <div className="apidocs-tool-card">
            <code>check_credits</code>
            <p>Check your current credit balance.</p>
          </div>
          <div className="apidocs-tool-card">
            <code>get_usage</code>
            <p>Query history and credit transactions.</p>
          </div>
        </div>
      </section>

      <section id="errors" className="apidocs-section">
        <h3>Error Codes</h3>
        <p>All errors return a JSON body with a <code>detail</code> field.</p>
        <CodeBlock>{`{ "detail": "Human-readable error message" }`}</CodeBlock>
        <table className="apidocs-error-table">
          <thead>
            <tr><th>Status</th><th>Meaning</th><th>Common causes</th></tr>
          </thead>
          <tbody>
            <tr><td><code>400</code></td><td>Bad Request</td><td>Invalid input, validation errors</td></tr>
            <tr><td><code>401</code></td><td>Unauthorized</td><td>Missing or invalid API key</td></tr>
            <tr><td><code>402</code></td><td>Payment Required</td><td>Insufficient credits</td></tr>
            <tr><td><code>403</code></td><td>Forbidden</td><td>Accessing another user's resource</td></tr>
            <tr><td><code>404</code></td><td>Not Found</td><td>Council, conversation, or query not found</td></tr>
            <tr><td><code>422</code></td><td>Unprocessable Entity</td><td>Empty question, invalid field values</td></tr>
            <tr><td><code>429</code></td><td>Too Many Requests</td><td>Rate limit or plan limit exceeded</td></tr>
            <tr><td><code>500</code></td><td>Internal Server Error</td><td>Unexpected server error</td></tr>
          </tbody>
        </table>
      </section>
    </div>
  );
}
