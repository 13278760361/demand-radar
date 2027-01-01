import assert from 'node:assert/strict';
import { promises as fs } from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { createRequestHandler } from '../host/http.js';
import { createLeadStore } from '../host/leads-store.js';

const PATH = '/api/dsh-demand-radar-workbench/leads';
const FIXED_NOW = new Date(2026, 11, 31, 18, 20, 0, 0);

function makeLead(id) {
  return {
    id,
    title: `线索 ${id}`,
    url: `https://example.org/${id}`,
    snippet: '摘要',
    source: 'zhihu',
    score: 70,
    grade: 'A',
    status: 'new',
    notes: '',
    review: { verdict: 'maybe', reason: '待核实', urgency: 'unknown', reply: '' },
    contacts: { emails: [], phones: [], wechat: [], telegram: [], whatsapp: [] },
    updated_at: '2026-12-19T04:00:42Z',
  };
}

async function setup(t) {
  const directory = await fs.mkdtemp(path.join(os.tmpdir(), 'dsh-demand-radar-http-'));
  t.after(() => fs.rm(directory, { recursive: true, force: true }));
  const filePath = path.join(directory, 'leads.json');
  await fs.writeFile(
    filePath,
    `${JSON.stringify({ version: 1, leads: [makeLead('ld_a'), makeLead('ld_b')], updated_at: '2026-12-19T04:01:47Z' }, null, 2)}\n`,
    'utf8',
  );
  const store = createLeadStore(filePath, { now: () => new Date(FIXED_NOW.getTime()) });
  const handler = createRequestHandler({ store });
  const server = http.createServer(handler);
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const address = server.address();
  const base = `http://127.0.0.1:${address.port}`;
  const close = () => new Promise((resolve, reject) => {
    server.close(error => (error ? reject(error) : resolve()));
    server.closeAllConnections?.();
  });
  t.after(close);
  return { base, filePath, directory, store };
}

async function readJson(filePath) {
  return JSON.parse(await fs.readFile(filePath, 'utf8'));
}

function post(base, body, headers = {}) {
  return fetch(`${base}${PATH}`, {
    method: 'POST',
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
      Origin: base,
      ...headers,
    },
    body: typeof body === 'string' ? body : JSON.stringify(body),
  });
}

test('GET returns a complete, non-cacheable snapshot with security headers', async (t) => {
  const { base, filePath } = await setup(t);
  const response = await fetch(`${base}${PATH}`);
  assert.equal(response.status, 200);
  assert.equal(response.headers.get('content-type'), 'application/json; charset=utf-8');
  assert.equal(response.headers.get('cache-control'), 'no-store');
  assert.equal(response.headers.get('x-content-type-options'), 'nosniff');
  assert.equal(response.headers.get('referrer-policy'), 'no-referrer');
  assert.equal(response.headers.get('access-control-allow-origin'), null);
  const payload = await response.json();
  assert.equal(payload.ok, true);
  assert.equal(payload.leads.length, 2);
  assert.equal(payload.leads[0].title, '线索 ld_a');
  assert.match(payload.revision, /^[a-f0-9]{64}$/);
  assert.equal(payload.updatedLeadId, undefined);
  assert.equal(payload.file.path, path.resolve(filePath));
});

test('HEAD returns the GET headers without a body', async (t) => {
  const { base } = await setup(t);
  const response = await fetch(`${base}${PATH}`, { method: 'HEAD' });
  assert.equal(response.status, 200);
  assert.equal(await response.text(), '');
  assert.match(response.headers.get('content-type'), /^application\/json/);
});

test('same-origin POST updates status and appends a timestamped note', async (t) => {
  const { base, filePath } = await setup(t);
  const response = await post(base, { id: 'ld_a', status: 'contacted', note: '已通过公开邮箱联系' });
  assert.equal(response.status, 200);
  const payload = await response.json();
  assert.equal(payload.ok, true);
  assert.equal(payload.updatedLeadId, 'ld_a');
  const updated = payload.leads.find(lead => lead.id === 'ld_a');
  assert.equal(updated.status, 'contacted');
  assert.match(updated.notes, /^\[\d{4}-\d{2}-\d{2} \d{2}:\d{2}\] 已通过公开邮箱联系$/);
  assert.equal(updated.updated_at, FIXED_NOW.toISOString().replace(/\.\d{3}Z$/, 'Z'));
  const after = await readJson(filePath);
  assert.equal(after.leads[0].status, 'contacted');
  assert.equal(after.leads[1].status, 'new');
});

test('a same-origin assertion is accepted when Origin is absent', async (t) => {
  const { base, filePath } = await setup(t);
  const response = await fetch(`${base}${PATH}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'Sec-Fetch-Site': 'same-origin',
    },
    body: JSON.stringify({ id: 'ld_a', status: 'reviewing' }),
  });
  assert.equal(response.status, 200);
  const after = await readJson(filePath);
  assert.equal(after.leads[0].status, 'reviewing');
});

test('a host-matching HTTPS Origin is accepted behind a TLS-terminating proxy', async (t) => {
  const { base } = await setup(t);
  const host = new URL(base).host;
  const response = await post(base, { id: 'ld_a', status: 'reviewing' }, { Origin: `https://${host}` });
  assert.equal(response.status, 200);
  assert.equal((await response.json()).leads[0].status, 'reviewing');
});

test('cross-origin, opaque, and cross-site writes are rejected before touching the store', async (t) => {
  const { base, filePath } = await setup(t);
  const original = await fs.readFile(filePath);
  const crossOrigin = await post(base, { id: 'ld_a', status: 'won' }, { Origin: 'https://evil.example' });
  assert.equal(crossOrigin.status, 403);
  assert.equal((await crossOrigin.json()).error.code, 'ORIGIN_NOT_ALLOWED');

  const noOrigin = await fetch(`${base}${PATH}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'Sec-Fetch-Site': 'cross-site' },
    body: JSON.stringify({ id: 'ld_a', status: 'won' }),
  });
  assert.equal(noOrigin.status, 403);

  const nullOrigin = await post(base, { id: 'ld_a', status: 'won' }, { Origin: 'null' });
  assert.equal(nullOrigin.status, 403);
  assert.deepEqual(await fs.readFile(filePath), original);
});

test('request content type, JSON shape, body size, and methods are validated', async (t) => {
  const { base, filePath } = await setup(t);
  const original = await fs.readFile(filePath);

  const wrongType = await post(base, { id: 'ld_a', status: 'won' }, { 'Content-Type': 'text/plain' });
  assert.equal(wrongType.status, 415);
  assert.equal((await wrongType.json()).error.code, 'CONTENT_TYPE_REQUIRED');

  const badJson = await post(base, '{not json');
  assert.equal(badJson.status, 400);
  assert.equal((await badJson.json()).error.code, 'INVALID_JSON');

  const nullBody = await post(base, 'null');
  assert.equal(nullBody.status, 400);
  assert.equal((await nullBody.json()).error.code, 'INVALID_REQUEST');

  const extraField = await post(base, { id: 'ld_a', status: 'won', notes: '越权字段' });
  assert.equal(extraField.status, 400);
  assert.equal((await extraField.json()).error.code, 'UNSUPPORTED_FIELD');

  const missingLead = await post(base, { id: 'ld_missing', status: 'won' });
  assert.equal(missingLead.status, 404);
  assert.equal((await missingLead.json()).error.code, 'LEAD_NOT_FOUND');

  const tooLarge = await post(base, { id: 'ld_a', note: 'a'.repeat(33 * 1024) });
  assert.equal(tooLarge.status, 413);
  assert.equal((await tooLarge.json()).error.code, 'REQUEST_TOO_LARGE');

  const remove = await fetch(`${base}${PATH}`, { method: 'DELETE' });
  assert.equal(remove.status, 405);
  assert.equal(remove.headers.get('allow'), 'GET, HEAD, POST');
  assert.equal((await remove.json()).error.code, 'METHOD_NOT_ALLOWED');
  assert.deepEqual(await fs.readFile(filePath), original);
});

test('missing store and unexpected handler errors return JSON without leaking details', async (t) => {
  const { base, filePath } = await setup(t);
  await fs.rm(filePath);
  const missing = await fetch(`${base}${PATH}`);
  assert.equal(missing.status, 404);
  const payload = await missing.json();
  assert.equal(payload.ok, false);
  assert.equal(payload.error.code, 'LEADS_NOT_FOUND');
  assert.match(payload.error.message, /leads\.json/);

  const brokenStore = {
    readSnapshot: async () => { throw new Error('secret stack detail'); },
    updateLead: async () => { throw new Error('secret stack detail'); },
  };
  const brokenServer = http.createServer(createRequestHandler({ store: brokenStore }));
  await new Promise(resolve => brokenServer.listen(0, '127.0.0.1', resolve));
  const brokenBase = `http://127.0.0.1:${brokenServer.address().port}`;
  t.after(() => new Promise((resolve, reject) => {
    brokenServer.close(error => (error ? reject(error) : resolve()));
    brokenServer.closeAllConnections?.();
  }));
  const brokenResponse = await fetch(`${brokenBase}${PATH}`);
  assert.equal(brokenResponse.status, 500);
  const brokenPayload = await brokenResponse.json();
  assert.equal(brokenPayload.error.code, 'INTERNAL_ERROR');
  assert.equal(JSON.stringify(brokenPayload).includes('secret'), false);
});

test('createRequestHandler rejects a missing store adapter', () => {
  assert.throws(() => createRequestHandler({}), TypeError);
});
