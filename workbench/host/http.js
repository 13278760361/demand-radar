/** HTTP adapter for the workbench's reads and same-origin follow-up writes. */
import { AcquisitionError } from './acquisition.js';
import { LeadStoreError } from './leads-store.js';

const MAX_BODY_BYTES = 32 * 1024;

class HttpError extends Error {
  constructor(code, message, status) {
    super(message);
    this.name = 'HttpError';
    this.code = code;
    this.status = status;
  }
}

function setCommonHeaders(res) {
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('Referrer-Policy', 'no-referrer');
}

function sendJson(res, status, payload, { head = false } = {}) {
  const body = Buffer.from(JSON.stringify(payload), 'utf8');
  setCommonHeaders(res);
  res.statusCode = status;
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.setHeader('Content-Length', String(body.length));
  if (head) {
    res.end();
    return;
  }
  res.end(body);
}

function sendError(res, error, { head = false } = {}) {
  if (error instanceof LeadStoreError || error instanceof HttpError || error instanceof AcquisitionError) {
    sendJson(
      res,
      error.status,
      { ok: false, error: { code: error.code, message: error.message } },
      { head },
    );
    return;
  }
  sendJson(
    res,
    500,
    { ok: false, error: { code: 'INTERNAL_ERROR', message: '服务器内部错误，请稍后重试。' } },
    { head },
  );
}

/**
 * Build the Node HTTP handler for one-click acquisition runs.
 *
 * @param {{ runner: {
 *   status: () => Promise<object>,
 *   start: (profile: unknown) => Promise<object>,
 *   cancel: () => Promise<object>,
 * } }} options
 */
export function createAcquisitionHandler({ runner }) {
  if (
    !runner
    || typeof runner.status !== 'function'
    || typeof runner.start !== 'function'
    || typeof runner.cancel !== 'function'
  ) {
    throw new TypeError('createAcquisitionHandler requires a runner');
  }

  return async function demandRadarAcquisitionHandler(req, res) {
    const method = req.method || 'GET';
    const isRead = method === 'GET' || method === 'HEAD';
    try {
      if (isRead) {
        const state = await runner.status();
        sendJson(res, 200, { ok: true, ...state }, { head: method === 'HEAD' });
        return;
      }
      if (method === 'POST') {
        if (!isSameOriginRequest(req)) {
          throw new HttpError('ORIGIN_NOT_ALLOWED', '仅允许从本机工作台同源发起获客。', 403);
        }
        const contentType = String(req.headers['content-type'] || '').toLowerCase();
        if (!contentType.startsWith('application/json')) {
          throw new HttpError('CONTENT_TYPE_REQUIRED', '请求必须使用 application/json。', 415);
        }
        const payload = await readJsonBody(req);
        if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
          throw new HttpError('INVALID_REQUEST', '请求体必须是一个 JSON 对象。', 400);
        }
        if (payload.action === 'cancel') {
          const state = await runner.cancel();
          sendJson(res, 200, { ok: true, ...state });
          return;
        }
        if (payload.action === 'start' || payload.action === undefined) {
          const state = await runner.start(payload.profile);
          sendJson(res, 200, { ok: true, ...state });
          return;
        }
        throw new HttpError('INVALID_ACTION', '不支持的获客操作。', 400);
      }
      res.setHeader('Allow', 'GET, HEAD, POST');
      throw new HttpError('METHOD_NOT_ALLOWED', '不支持的请求方法。', 405);
    } catch (error) {
      sendError(res, error, { head: method === 'HEAD' });
    }
  };
}

function isSameOriginRequest(req) {
  const host = req.headers.host;
  if (typeof host !== 'string' || !host) return false;
  // Match DSH's own browser trust fence: an absent Origin is not an error
  // (the Host fence and required login still apply), and a TLS-terminating
  // proxy may leave the transport as HTTP while the browser sends HTTPS.
  if (req.headers['sec-fetch-site'] === 'cross-site') return false;
  const origin = req.headers.origin;
  if (origin === undefined) return true;
  if (typeof origin !== 'string' || origin === 'null') return false;
  let originUrl;
  let hostUrl;
  try {
    originUrl = new URL(origin);
    if (originUrl.protocol !== 'http:' && originUrl.protocol !== 'https:') return false;
    hostUrl = new URL(`${originUrl.protocol}//${host}`);
  } catch {
    return false;
  }
  return originUrl.host === hostUrl.host;
}

function readJsonBody(req) {
  return new Promise((resolve, reject) => {
    let size = 0;
    let tooLarge = false;
    const chunks = [];
    req.on('data', chunk => {
      size += chunk.length;
      if (size > MAX_BODY_BYTES || tooLarge) {
        tooLarge = true;
        chunks.length = 0;
        return;
      }
      chunks.push(chunk);
    });
    req.on('end', () => {
      if (tooLarge) {
        reject(new HttpError('REQUEST_TOO_LARGE', '请求体过大。', 413));
        return;
      }
      const text = Buffer.concat(chunks).toString('utf8');
      try {
        resolve(JSON.parse(text));
      } catch {
        reject(new HttpError('INVALID_JSON', '请求体不是有效的 JSON。', 400));
      }
    });
    req.on('error', () => {
      reject(new HttpError('REQUEST_READ_FAILED', '读取请求体失败。', 400));
    });
  });
}

/**
 * Build the Node HTTP handler registered on the DSH web server.
 *
 * @param {{ store: ReturnType<import('./leads-store.js').createLeadStore> }} options Store.
 */
export function createRequestHandler({ store }) {
  if (!store || typeof store.readSnapshot !== 'function' || typeof store.updateLead !== 'function') {
    throw new TypeError('createRequestHandler requires a lead store');
  }

  return async function demandRadarWorkbenchHandler(req, res) {
    const method = req.method || 'GET';
    const isRead = method === 'GET' || method === 'HEAD';

    try {
      if (isRead) {
        const snapshot = await store.readSnapshot();
        sendJson(res, 200, { ok: true, ...snapshot }, { head: method === 'HEAD' });
        return;
      }

      if (method === 'POST') {
        if (!isSameOriginRequest(req)) {
          throw new HttpError('ORIGIN_NOT_ALLOWED', '仅允许从本机工作台同源保存。', 403);
        }
        const contentType = String(req.headers['content-type'] || '').toLowerCase();
        if (!contentType.startsWith('application/json')) {
          throw new HttpError('CONTENT_TYPE_REQUIRED', '请求必须使用 application/json。', 415);
        }
        const payload = await readJsonBody(req);
        const snapshot = await store.updateLead(payload);
        sendJson(res, 200, { ok: true, ...snapshot });
        return;
      }

      res.setHeader('Allow', 'GET, HEAD, POST');
      throw new HttpError('METHOD_NOT_ALLOWED', '不支持的请求方法。', 405);
    } catch (error) {
      sendError(res, error, { head: method === 'HEAD' });
    }
  };
}
