const HOP_BY_HOP_REQUEST_HEADERS = new Set([
  'host',
  'connection',
  'keep-alive',
  'transfer-encoding',
  'upgrade',
  'accept-encoding',
  'cf-connecting-ip',
  'cf-ray',
  'cf-visitor',
  'cf-ipcountry',
  'x-forwarded-host',
]);

const HOP_BY_HOP_RESPONSE_HEADERS = new Set([
  'connection',
  'keep-alive',
  'transfer-encoding',
  'content-encoding',
  'content-length',
]);

function normalizeOrigin(value) {
  if (typeof value !== 'string') return '';
  const trimmed = value.trim().replace(/\/+$/, '');
  if (!trimmed) return '';
  // Accept bare hostnames (e.g. "my-app.up.railway.app") by defaulting to https.
  const withScheme = /^[a-z][a-z0-9+.-]*:\/\//i.test(trimmed)
    ? trimmed
    : `https://${trimmed}`;
  try {
    return new URL(withScheme).origin;
  } catch {
    return '';
  }
}

export function resolveUpstreamUrl(requestUrl, env = {}) {
  const url = new URL(requestUrl);
  const apiTarget = normalizeOrigin(env?.API_TARGET);
  const diseaseTarget = normalizeOrigin(env?.DISEASE_API_TARGET);
  const isDiseaseRoute =
    url.pathname === '/api/v1/ml' || url.pathname.startsWith('/api/v1/ml/');

  const targetOrigin = isDiseaseRoute ? diseaseTarget || apiTarget : apiTarget;
  if (!targetOrigin) {
    return null;
  }

  return new URL(`${url.pathname}${url.search}`, targetOrigin).toString();
}

export async function onRequest({ request, env }) {
  const upstreamUrl = resolveUpstreamUrl(request.url, env);
  if (!upstreamUrl) {
    return new Response(
      JSON.stringify({
      detail:
        'Backend API_TARGET is not configured in environment variables.',
      }),
      {
        status: 503,
        headers: { 'content-type': 'application/json' },
      },
    );
  }

  const incomingUrl = new URL(request.url);
  const forwardHeaders = new Headers();
  for (const [key, value] of request.headers.entries()) {
    if (!HOP_BY_HOP_REQUEST_HEADERS.has(key.toLowerCase())) {
      forwardHeaders.set(key, value);
    }
  }
  forwardHeaders.set('accept-encoding', 'identity');
  forwardHeaders.set('x-forwarded-host', incomingUrl.host);
  forwardHeaders.set(
    'x-forwarded-proto',
    incomingUrl.protocol.replace(/:$/, ''),
  );

  const method = request.method.toUpperCase();
  const init = {
    method,
    headers: forwardHeaders,
    redirect: 'manual',
  };

  if (method !== 'GET' && method !== 'HEAD' && request.body !== null) {
    init.body = request.body;
    init.duplex = 'half';
  }

  let upstreamResponse;
  try {
    upstreamResponse = await fetch(upstreamUrl, init);
  } catch {
    return new Response(
      JSON.stringify({ detail: 'Upstream backend service is unreachable.' }),
      {
        status: 502,
        headers: { 'content-type': 'application/json' },
      },
    );
  }

  const responseHeaders = new Headers();
  for (const [key, value] of upstreamResponse.headers.entries()) {
    if (!HOP_BY_HOP_RESPONSE_HEADERS.has(key.toLowerCase())) {
      responseHeaders.append(key, value);
    }
  }

  return new Response(upstreamResponse.body, {
    status: upstreamResponse.status,
    statusText: upstreamResponse.statusText,
    headers: responseHeaders,
  });
}
