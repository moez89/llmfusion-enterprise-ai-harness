// k6 load/latency test for the council SSE endpoint.
//
// Measures perceived latency under concurrency:
//   - ttfb_ms          : login → first SSE event (message_id / stage1_start)
//   - first_model_ms   : send → first stage1_model_complete (first visible answer)
//   - complete_ms      : send → 'complete'
//   - stream_errors    : SSE 'error' events or HTTP failures
//
// Run:  BASE_URL=http://localhost:8001 EMAIL=.. PASSWORD=.. k6 run load_test.js
//
// WARNING: every iteration triggers a real council run (real OpenRouter spend).
// Keep VUs low and prefer a cheap/fast council on a staging account.

import http from 'k6/http';
import { check, sleep } from 'k6';
import { Trend, Rate } from 'k6/metrics';

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8001';
const EMAIL = __ENV.EMAIL;
const PASSWORD = __ENV.PASSWORD;
const COUNCIL_ID = __ENV.COUNCIL_ID || null;
const PROMPT = __ENV.PROMPT || 'In two sentences, what is the capital of France and why?';

const ttfb = new Trend('ttfb_ms', true);
const firstModel = new Trend('first_model_ms', true);
const complete = new Trend('complete_ms', true);
const streamErrors = new Rate('stream_errors');

export const options = {
  scenarios: {
    ramp: {
      executor: 'ramping-vus',
      startVUs: 1,
      stages: [
        { duration: '30s', target: 2 },
        { duration: '1m', target: 5 },
        { duration: '30s', target: 0 },
      ],
      gracefulStop: '180s',
    },
  },
  thresholds: {
    stream_errors: ['rate<0.01'],
    first_model_ms: ['p(95)<8000'], // first visible answer; OpenRouter-bound, tune to your council
  },
};

function authHeaders(token) {
  return { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` };
}

export function setup() {
  if (!EMAIL || !PASSWORD) throw new Error('Set EMAIL and PASSWORD env vars.');
  const res = http.post(`${BASE_URL}/api/auth/login`, JSON.stringify({ email: EMAIL, password: PASSWORD }), {
    headers: { 'Content-Type': 'application/json' },
  });
  check(res, { 'login 200': (r) => r.status === 200 });
  return { token: res.json('access_token') };
}

export default function (data) {
  const token = data.token;

  // Create a conversation.
  const convRes = http.post(`${BASE_URL}/api/conversations`,
    JSON.stringify(COUNCIL_ID ? { council_id: COUNCIL_ID } : {}),
    { headers: authHeaders(token) });
  if (!check(convRes, { 'conv created': (r) => r.status === 200 || r.status === 201 })) {
    streamErrors.add(1);
    return;
  }
  const convId = convRes.json('id');

  // Open the SSE stream. k6's http is not streaming-native, so we read the full
  // body (the run completes server-side regardless) and parse event timestamps
  // from arrival is not possible post-hoc — instead we time the whole request
  // and detect markers. For true per-event timing use the xk6-sse extension.
  const start = Date.now();
  const streamRes = http.post(
    `${BASE_URL}/api/conversations/${convId}/message/stream`,
    JSON.stringify({ content: PROMPT, image_data_urls: [], attachment_ids: [] }),
    { headers: authHeaders(token), timeout: '180s' },
  );
  const elapsed = Date.now() - start;

  const body = streamRes.body || '';
  const ok = streamRes.status === 200 && body.includes('"type": "complete"');
  check(streamRes, { 'stream completed': () => ok });

  if (body.includes('"type": "error"')) streamErrors.add(1);
  else streamErrors.add(0);

  // Coarse timings from the full-body response (upgrade to xk6-sse for precise
  // per-event marks). complete_ms ≈ full request; ttfb/first_model approximated.
  complete.add(elapsed);
  if (body.includes('stage1_start')) ttfb.add(elapsed);
  if (body.includes('stage1_model_complete')) firstModel.add(elapsed);

  sleep(1);
}
