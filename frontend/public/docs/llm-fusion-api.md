# LLM Fusion — API & MCP Documentation

Integrate the full 3-stage multi-model deliberation system into your
applications via REST API or MCP server.

- **Base URL:** `https://api.llmfusion.app/api/v1/`
- **Legacy alias:** `https://console.llmfusion.app` serves the identical API for existing integrations — it remains available, no action required.
- **Auth:** Bearer API key (prefix `lc_`)
- **MCP SSE URL:** `https://api.llmfusion.app/mcp/sse`

---

## Table of contents

1. [Authentication](#authentication)
2. [REST API](#rest-api)
   - [Query](#query)
   - [Councils](#councils)
   - [Models](#models)
   - [Conversations](#conversations)
   - [Account](#account)
3. [MCP Server](#mcp-server)
4. [Error Codes](#error-codes)

---

## Authentication

All API requests require an API key. Create one in the
**API Keys** page in your dashboard. Keys start with `lc_` and the raw
value is shown **once** at creation — store it securely. You can
create up to 10 keys and revoke them at any time.

Pass your key as a Bearer token in the `Authorization` header:

```
Authorization: Bearer lc_YOUR_API_KEY
```

---

## REST API

### Query

#### `POST /api/v1/query`

Run a question through the full 3-stage council deliberation in a
single call.

**Request body**

```json
{
  "question": "string (required)",
  "council_id": "string (optional — UUID or template slug)"
}
```

**Response**

```json
{
  "conversation_id": "uuid",
  "question": "your question",
  "stage1": [
    { "model": "openai/gpt-5.1", "content": "..." },
    { "model": "anthropic/claude-sonnet-4.5", "content": "..." }
  ],
  "stage2": [
    {
      "model": "openai/gpt-5.1",
      "raw_text": "...",
      "parsed_ranking": ["Response C", "Response A", "Response B"]
    }
  ],
  "stage3": {
    "model": "google/gemini-3.1-pro-preview",
    "response": "..."
  },
  "metadata": {
    "label_to_model": { "Response A": "openai/gpt-5.1" },
    "aggregate_rankings": [
      {
        "model": "anthropic/claude-sonnet-4.5",
        "average_rank": 1.5,
        "rankings_count": 3
      }
    ]
  }
}
```

**Council resolution** — if `council_id` is omitted, the system uses
your default council, falling back to the General Council template.
You can pass a UUID or a template slug (e.g. `"reasoning"`,
`"coders"`, `"general"`).

**Examples**

Python:

```python
import requests

resp = requests.post(
    "https://api.llmfusion.app/api/v1/query",
    headers={"Authorization": "Bearer lc_YOUR_KEY"},
    json={
        "question": "What is the best sorting algorithm?",
        "council_id": "reasoning",
    },
)
data = resp.json()
print(data["stage3"]["response"])
```

TypeScript:

```ts
const res = await fetch("https://api.llmfusion.app/api/v1/query", {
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
console.log(data.stage3.response);
```

cURL:

```bash
curl -X POST https://api.llmfusion.app/api/v1/query \
  -H "Authorization: Bearer lc_YOUR_KEY" \
  -H "Content-Type: application/json" \
  -d '{"question":"What is the best sorting algorithm?","council_id":"reasoning"}'
```

---

### Councils

Manage your custom councils and browse templates. Each council
defines a group of LLM members and a chairman that synthesizes the
final answer.

#### `GET /api/v1/councils`

List all councils (custom + templates).

```json
[
  {
    "id": "uuid",
    "name": "My Research Team",
    "description": "Custom council for research",
    "member_models": [
      "openai/gpt-5.1",
      "anthropic/claude-sonnet-4.5"
    ],
    "chairman_model": "google/gemini-3.1-pro-preview",
    "is_template": false,
    "template_slug": null,
    "is_owner": true
  }
]
```

#### `GET /api/v1/councils/{council_id}`

Get a single council by ID.

```json
{
  "id": "uuid",
  "name": "Reasoning",
  "member_models": ["..."],
  "chairman_model": "...",
  "is_template": true,
  "template_slug": "reasoning",
  "is_owner": false
}
```

#### `POST /api/v1/councils`

Create a custom council.

**Request body**

```json
{
  "name": "string (required, max 100 chars)",
  "member_models": ["model_id"],
  "chairman_model": "model_id",
  "description": "string (optional)"
}
```

Constraints: 1–12 member models; `chairman_model` must NOT also
appear in `member_models`.

**Example (Python)**

```python
resp = requests.post(
    "https://api.llmfusion.app/api/v1/councils",
    headers={"Authorization": "Bearer lc_YOUR_KEY"},
    json={
        "name": "My Research Team",
        "member_models": [
            "openai/gpt-5.1",
            "anthropic/claude-sonnet-4.5",
            "x-ai/grok-4.3",
        ],
        "chairman_model": "google/gemini-3.1-pro-preview",
    },
)
print(resp.json()["id"])
```

#### `PUT /api/v1/councils/{council_id}`

Update a custom council. All fields are optional.

```json
{
  "name": "string (optional)",
  "description": "string (optional)",
  "member_models": ["model_id"],
  "chairman_model": "model_id"
}
```

#### `DELETE /api/v1/councils/{council_id}`

Delete a custom council. Returns `204 No Content`.

---

### Models

#### `GET /api/v1/models`

Browse the full catalogue of available LLM models from OpenRouter.

```json
{
  "models": [
    {
      "id": "openai/gpt-5.1",
      "name": "GPT-5.1",
      "context_length": 128000,
      "pricing": {
        "prompt": "0.000005",
        "completion": "0.000015"
      },
      "supports_images": true
    }
  ]
}
```

---

### Conversations

Retrieve and export past council conversations.

#### `GET /api/v1/conversations`

List all conversations.

```json
[
  {
    "id": "uuid",
    "created_at": "2026-06-07T12:00:00",
    "title": "Best sorting algorithm",
    "message_count": 2,
    "council_id": "uuid",
    "council_name": "Reasoning",
    "folder_id": null
  }
]
```

#### `GET /api/v1/conversations/{conversation_id}`

Get the full conversation with all messages and stages.

```json
{
  "id": "uuid",
  "created_at": "2026-06-07T12:00:00",
  "title": "Best sorting algorithm",
  "council_name": "Reasoning",
  "member_count": 4,
  "messages": [
    {
      "role": "user",
      "content": "What is the best sorting algorithm?"
    },
    {
      "role": "assistant",
      "stage1": ["..."],
      "stage2": ["..."],
      "stage3": { "model": "...", "response": "..." },
      "metadata": { },
      "status": "complete"
    }
  ]
}
```

#### `GET /api/v1/conversations/{conversation_id}/export`

Download a conversation as Markdown (`Content-Type: text/markdown`).

---

### Account

Check your profile, credit balance, and usage history.

#### `GET /api/v1/me`

```json
{
  "id": "uuid",
  "email": "you@example.com",
  "display_name": "Your Name",
  "email_verified": true,
  "default_council_id": "uuid",
  "referral_code": "abc123"
}
```

#### `GET /api/v1/credits`

Check your credit balance. 1 credit = 1¢, so `balance_cents` equals
your credit count.

```json
{
  "balance_cents": 500,
  "balance_credits": 500
}
```

Example:

```bash
curl https://api.llmfusion.app/api/v1/credits \
  -H "Authorization: Bearer lc_YOUR_KEY"
```

#### `GET /api/v1/usage`

Get recent queries and credit transactions.

```json
{
  "queries": [
    {
      "id": "uuid",
      "created_at": "2026-06-07T12:00:00",
      "models_used": [
        "openai/gpt-5.1",
        "anthropic/claude-sonnet-4.5"
      ],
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
}
```

---

## MCP Server

LLM Fusion is available as an
[MCP (Model Context Protocol)](https://modelcontextprotocol.io)
server, allowing AI agents like Claude, Cursor, and other
MCP-compatible clients to access the council directly.

### Connection

- **SSE URL:** `https://api.llmfusion.app/mcp/sse`
- **Auth:** `Authorization: Bearer lc_YOUR_KEY`

### Client configuration

Add this to your MCP client configuration (Claude Desktop, Cursor,
etc.):

```json
{
  "mcpServers": {
    "llm-fusion": {
      "url": "https://api.llmfusion.app/mcp/sse",
      "headers": {
        "Authorization": "Bearer lc_YOUR_KEY"
      }
    }
  }
}
```

### Available tools

| Tool | Description | Required params |
|---|---|---|
| `query_council` | Run a question through the 3-stage deliberation system. | `question` (and optional `council_id`) |
| `list_councils` | List all custom councils and available templates. | — |
| `create_council` | Create a new custom council. | `name`, `member_models`, `chairman_model` (optional `description`) |
| `update_council` | Update an existing council. | `council_id` (optional `name`, `member_models`, `chairman_model`, `description`) |
| `delete_council` | Delete a custom council (must keep at least one). | `council_id` |
| `list_models` | Browse all available LLM models. | — |
| `list_conversations` | List recent conversations. | — |
| `get_conversation` | Get full content of a conversation. | `conversation_id` |
| `get_query_detail` | Retrieve metadata for a past query log entry. | `query_id` |
| `check_credits` | Check current credit balance. | — |
| `get_usage` | Get recent query history and credit transactions. | — |

---

## Error Codes

All errors return a JSON body with a `detail` field.

```json
{ "detail": "Human-readable error message" }
```

| Status | Meaning | Common causes |
|---|---|---|
| `400` | Bad Request | Invalid input, validation errors, duplicate models |
| `401` | Unauthorized | Missing or invalid API key / token |
| `402` | Payment Required | Insufficient credits — top up your balance |
| `403` | Forbidden | Accessing another user's resource |
| `404` | Not Found | Council, conversation, or query not found |
| `422` | Unprocessable Entity | Empty question, invalid field values |
| `429` | Too Many Requests | Rate limit exceeded |
| `500` | Internal Server Error | Unexpected server error |
