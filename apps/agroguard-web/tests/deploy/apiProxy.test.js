import assert from 'node:assert/strict';
import test from 'node:test';

import { onRequest, resolveUpstreamUrl } from '../../functions/api/[[path]].js';
import netlifyProxyHandler from '../../netlify/edge-functions/api-proxy.js';

test('resolveUpstreamUrl routes general API requests to API_TARGET', () => {
  const resolved = resolveUpstreamUrl(
    'https://agroguard.pages.dev/api/v1/auth/login?foo=bar',
    { API_TARGET: 'https://owner-agroguard.hf.space/' },
  );
  assert.equal(
    resolved,
    'https://owner-agroguard.hf.space/api/v1/auth/login?foo=bar',
  );
});

test('resolveUpstreamUrl routes ML endpoints to API_TARGET by default or DISEASE_API_TARGET when set', () => {
  const singleContainerUrl = resolveUpstreamUrl(
    'https://agroguard.pages.dev/api/v1/ml/predict',
    { API_TARGET: 'https://owner-agroguard.hf.space' },
  );
  assert.equal(
    singleContainerUrl,
    'https://owner-agroguard.hf.space/api/v1/ml/predict',
  );

  const splitContainerUrl = resolveUpstreamUrl(
    'https://agroguard.pages.dev/api/v1/ml/groups',
    {
      API_TARGET: 'https://owner-agroguard.hf.space',
      DISEASE_API_TARGET: 'https://owner-disease.hf.space/',
    },
  );
  assert.equal(
    splitContainerUrl,
    'https://owner-disease.hf.space/api/v1/ml/groups',
  );
});

test('onRequest returns 503 JSON when API_TARGET is not configured', async () => {
  const request = new Request('https://agroguard.pages.dev/api/v1/regions');
  const response = await onRequest({ request, env: {} });

  assert.equal(response.status, 503);
  const payload = await response.json();
  assert.match(payload.detail, /API_TARGET/);
});

test('onRequest forwards method, query, auth headers, body, and streams upstream response', async (t) => {
  const originalFetch = globalThis.fetch;
  let capturedUrl = null;
  let capturedInit = null;

  globalThis.fetch = async (url, init) => {
    capturedUrl = url;
    capturedInit = init;
    return new Response('data: {"chunk":"hello"}\n\n', {
      status: 200,
      headers: {
        'content-type': 'text/event-stream',
        connection: 'keep-alive',
        'x-backend-ok': 'yes',
      },
    });
  };
  t.after(() => {
    globalThis.fetch = originalFetch;
  });

  const request = new Request(
    'https://agroguard.pages.dev/api/v1/chat?lang=my',
    {
      method: 'POST',
      headers: {
        authorization: 'Bearer secret-token',
        'content-type': 'application/json',
        'cf-ray': 'should-be-stripped',
      },
      body: JSON.stringify({ message: 'rice blight' }),
    },
  );

  const response = await onRequest({
    request,
    env: { API_TARGET: 'https://owner-agroguard.hf.space' },
  });

  assert.equal(capturedUrl, 'https://owner-agroguard.hf.space/api/v1/chat?lang=my');
  assert.equal(capturedInit.method, 'POST');
  assert.equal(capturedInit.headers.get('authorization'), 'Bearer secret-token');
  assert.equal(capturedInit.headers.get('content-type'), 'application/json');
  assert.equal(capturedInit.headers.get('cf-ray'), null);
  assert.equal(capturedInit.headers.get('x-forwarded-host'), 'agroguard.pages.dev');
  assert.equal(capturedInit.headers.get('x-forwarded-proto'), 'https');

  const forwardedBody = await new Response(capturedInit.body).text();
  assert.equal(forwardedBody, JSON.stringify({ message: 'rice blight' }));

  assert.equal(response.status, 200);
  assert.equal(response.headers.get('content-type'), 'text/event-stream');
  assert.equal(response.headers.get('connection'), null);
  assert.equal(response.headers.get('x-backend-ok'), 'yes');
  assert.equal(await response.text(), 'data: {"chunk":"hello"}\n\n');
});

test('Netlify Edge Function proxies /api/* using Netlify.env.get("API_TARGET")', async (t) => {
  const originalFetch = globalThis.fetch;
  const originalNetlify = globalThis.Netlify;
  let capturedUrl = null;

  globalThis.Netlify = {
    env: {
      get: (key) =>
        key === 'API_TARGET'
          ? 'https://agroguard-production.up.railway.app/'
          : undefined,
    },
  };
  globalThis.fetch = async (url) => {
    capturedUrl = url;
    return new Response(JSON.stringify({ status: 'ok' }), {
      status: 200,
      headers: {
        'content-type': 'application/json',
        'content-encoding': 'gzip',
      },
    });
  };
  t.after(() => {
    globalThis.fetch = originalFetch;
    globalThis.Netlify = originalNetlify;
  });

  const request = new Request(
    'https://agroguard-v1.netlify.app/api/v1/ml/groups',
  );
  const response = await netlifyProxyHandler(request);

  assert.equal(
    capturedUrl,
    'https://agroguard-production.up.railway.app/api/v1/ml/groups',
  );
  assert.equal(response.status, 200);
  assert.equal(response.headers.get('content-encoding'), null);
  assert.deepEqual(await response.json(), { status: 'ok' });
});
