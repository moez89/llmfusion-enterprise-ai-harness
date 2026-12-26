import { esc, breadcrumbJsonLd, webPageJsonLd, staticChrome, staticNav, staticFooter } from './_shared.mjs';

const path = '/developers';
const title = 'Developer Documentation — REST API & MCP Server | LLM Fusion';
const description = 'Integrate multi-model AI deliberation into your apps. REST API for council queries, custom councils, conversations, and credits. MCP server for Claude, Cursor, and other AI agents. Bearer-token auth with lc_ prefix keys.';
const ogTitle = 'Build with multi-model intelligence.';

const SITE_URL = 'https://llmfusion.app';
const API_BASE = 'https://api.llmfusion.app';

function renderStatic() {
  return staticChrome(`
${staticNav('Developers')}
<div class="wrap">
  <p style="text-transform:uppercase;font-size:12px;letter-spacing:1.5px;color:#d97757;margin:0 0 12px 0;font-weight:600;">DEVELOPER DOCUMENTATION</p>
  <h1>Build with <em>multi-model intelligence.</em></h1>
  <p style="font-size:18px;color:#3a3a37;margin:0 0 32px;">Integrate the full 3-stage deliberation system into your applications via REST API or MCP server.</p>

  <h2>Authentication</h2>
  <p>All API requests require a Bearer token. Create API keys in your Settings page. Keys use the <code>lc_</code> prefix.</p>
  <p><strong>Base URL:</strong> <code>${esc(API_BASE)}/api/v1/</code></p>

  <h2>REST API Endpoints</h2>

  <h3>Query</h3>
  <p><strong>POST /api/v1/query</strong> — Run a full 3-stage council deliberation. Pass a <code>question</code> (required) and optional <code>council_id</code> (UUID or template slug like "reasoning", "coders", "general").</p>

  <h3>Councils</h3>
  <ul>
    <li><strong>GET /api/v1/councils</strong> — List all councils (custom + templates)</li>
    <li><strong>GET /api/v1/councils/{id}</strong> — Get a single council</li>
    <li><strong>POST /api/v1/councils</strong> — Create a custom council (name, member_models, chairman_model required)</li>
    <li><strong>PUT /api/v1/councils/{id}</strong> — Update a custom council</li>
    <li><strong>DELETE /api/v1/councils/{id}</strong> — Delete a custom council</li>
  </ul>

  <h3>Models</h3>
  <p><strong>GET /api/v1/models</strong> — List all available LLM models from the OpenRouter catalogue.</p>

  <h3>Conversations</h3>
  <ul>
    <li><strong>GET /api/v1/conversations</strong> — List all conversations</li>
    <li><strong>GET /api/v1/conversations/{id}</strong> — Get full conversation with all messages and stages</li>
    <li><strong>GET /api/v1/conversations/{id}/export</strong> — Download conversation as Markdown</li>
  </ul>

  <h3>Account</h3>
  <ul>
    <li><strong>GET /api/v1/me</strong> — Get your profile</li>
    <li><strong>GET /api/v1/credits</strong> — Check your credit balance</li>
    <li><strong>GET /api/v1/usage</strong> — Get recent queries and credit transactions</li>
  </ul>

  <h2>MCP Server</h2>
  <p>LLM Fusion is available as an MCP (Model Context Protocol) server for AI agents like Claude, Cursor, and other MCP-compatible clients.</p>
  <p><strong>SSE URL:</strong> <code>${esc(API_BASE)}/mcp/sse</code></p>
  <p>Available tools: <code>query_council</code>, <code>list_councils</code>, <code>create_council</code>, <code>update_council</code>, <code>delete_council</code>, <code>list_models</code>, <code>list_conversations</code>, <code>get_conversation</code>, <code>get_query_detail</code>, <code>check_credits</code>, <code>get_usage</code>.</p>

  <h2>Error Codes</h2>
  <table>
    <thead><tr><th>Status</th><th>Meaning</th></tr></thead>
    <tbody>
      <tr><td>400</td><td>Bad Request — invalid input or validation errors</td></tr>
      <tr><td>401</td><td>Unauthorized — missing or invalid API key</td></tr>
      <tr><td>402</td><td>Payment Required — insufficient credits</td></tr>
      <tr><td>403</td><td>Forbidden — accessing another user's resource</td></tr>
      <tr><td>404</td><td>Not Found — council or conversation not found</td></tr>
      <tr><td>422</td><td>Unprocessable Entity — empty question or invalid values</td></tr>
      <tr><td>429</td><td>Too Many Requests — rate limit exceeded</td></tr>
      <tr><td>500</td><td>Internal Server Error</td></tr>
    </tbody>
  </table>

  ${staticFooter(SITE_URL, path)}
</div>`);
}

const meta = { path, title, description, ogTitle, renderStatic };
meta.jsonLd = [
  webPageJsonLd(meta, SITE_URL),
  breadcrumbJsonLd('Developers', SITE_URL, path),
];
export default meta;
