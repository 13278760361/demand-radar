import assert from 'node:assert/strict';
import { promises as fs } from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import {
  AcquisitionError,
  buildAcquisitionPrompt,
  createAcquisitionRunner,
  normalizeProfileInput,
  readProfile,
  resolveConfigPath,
  saveProfile,
} from '../host/acquisition.js';
import { createAcquisitionHandler } from '../host/http.js';
import { createLeadStore } from '../host/leads-store.js';

const PROFILE = {
  productName: '示例产品',
  productDesc: '一份不存在的合成产品说明',
  valueProp: '让合成测试更快',
  customerProfile: '自动化测试团队',
  keywords: '合成测试, 需求雷达',
  regions: '中国大陆',
};

function makeLead(id) {
  return {
    id,
    title: `合成线索 ${id}`,
    url: `https://example.org/${id}`,
    snippet: '合成摘要',
    source: 'web',
    score: 60,
    grade: 'B',
    status: 'new',
    notes: '',
    updated_at: '2026-12-19T04:00:42Z',
  };
}

async function directory(t) {
  const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'dsh-demand-radar-acquisition-'));
  t.after(() => fs.rm(dir, { recursive: true, force: true }));
  return dir;
}

async function writeLeads(filePath, ids) {
  await fs.writeFile(
    filePath,
    `${JSON.stringify({ version: 1, leads: ids.map(makeLead) }, null, 2)}\n`,
    'utf8',
  );
}

class FakeSessions {
  constructor({ promptError = null } = {}) {
    this.agents = new Map();
    this.creates = [];
    this.renames = [];
    this.prompts = [];
    this.cancels = [];
    this.promptError = promptError;
  }

  async create(request) {
    this.creates.push(request);
    const sessionId = `session-${this.agents.size + 1}`;
    let resolveIdle;
    const idle = new Promise(resolve => { resolveIdle = resolve; });
    const session = {
      seq: 0,
      events: [],
      snapshotEvents(offset) { return this.events.filter(event => event.seq >= offset); },
      append(type, data) {
        const event = { type, data, seq: this.seq };
        this.seq += 1;
        this.events.push(event);
        return event;
      },
    };
    const agent = { session, status: 'idle', whenIdle: () => idle };
    this.agents.set(sessionId, { agent, resolveIdle });
    return { sessionId };
  }

  async rename(request) {
    this.renames.push(request);
    return { title: request.title, seq: 0 };
  }

  async prompt(request, signal) {
    this.prompts.push({ request, signal });
    if (this.promptError) throw this.promptError;
    this.getAgent(request.sessionId).status = 'running';
  }

  async cancel(request) {
    this.cancels.push(request);
    return { accepted: true };
  }

  getAgent(sessionId) { return this.agents.get(sessionId)?.agent; }

  resolveIdle(sessionId) { this.agents.get(sessionId)?.resolveIdle(); }
}

function contextFor(sessions) {
  return {
    get(name) {
      if (name === 'sessionController') return sessions;
      if (name === 'agents') return { get: sessionId => sessions.getAgent(sessionId) };
      return undefined;
    },
  };
}

async function settle(predicate) {
  for (let attempt = 0; attempt < 100; attempt += 1) {
    const result = await predicate();
    if (result) return result;
    await new Promise(resolve => setTimeout(resolve, 2));
  }
  throw new Error('condition did not settle');
}

test('profile input accepts the six workbench fields and rejects incomplete or unknown input', () => {
  const normalized = normalizeProfileInput({
    ...PROFILE,
    productName: `  ${PROFILE.productName}  `,
    keywords: ' 三个词，另一个词,三个词 ',
  });
  assert.equal(normalized.productName, '示例产品');
  assert.equal(normalized.keywords, '三个词，另一个词,三个词');
  assert.throws(
    () => normalizeProfileInput({ ...PROFILE, productName: '' }),
    error => error instanceof AcquisitionError && error.code === 'ACQ_PROFILE_INCOMPLETE',
  );
  assert.throws(
    () => normalizeProfileInput({ ...PROFILE, keywords: ' , , ' }),
    error => error instanceof AcquisitionError && error.code === 'ACQ_PROFILE_INCOMPLETE',
  );
  assert.throws(
    () => normalizeProfileInput({ ...PROFILE, extra: 'nope' }),
    error => error instanceof AcquisitionError && error.code === 'ACQ_UNSUPPORTED_FIELD',
  );
  assert.throws(
    () => normalizeProfileInput({ ...PROFILE, productName: 'x'.repeat(121) }),
    error => error instanceof AcquisitionError && error.code === 'ACQ_FIELD_TOO_LONG',
  );
});

test('profile save creates config.json and later updates preserve unrelated fields and languages', async (t) => {
  const dir = await directory(t);
  const leadsFilePath = path.join(dir, 'leads.json');
  const configPath = resolveConfigPath(leadsFilePath);
  assert.equal(configPath, path.join(dir, 'config.json'));
  assert.deepEqual(await readProfile(leadsFilePath), {
    productName: '', productDesc: '', valueProp: '', customerProfile: '', keywords: '', regions: '',
  });
  const normalized = normalizeProfileInput(PROFILE);
  await saveProfile(leadsFilePath, normalized);
  let saved = JSON.parse(await fs.readFile(configPath, 'utf8'));
  assert.equal(saved.version, 1);
  assert.equal(saved.product.name, PROFILE.productName);
  assert.deepEqual(saved.target.keywords, ['合成测试', '需求雷达']);
  assert.deepEqual(saved.target.languages, ['zh', 'en']);
  assert.ok(saved.created_at);
  assert.ok(saved.updated_at);
  assert.deepEqual(await readProfile(leadsFilePath), {
    ...PROFILE,
    keywords: '合成测试, 需求雷达',
  });

  await fs.writeFile(configPath, `${JSON.stringify({
    ...saved,
    channels: ['zhihu'],
    custom_note: 'keep me',
    product: { ...saved.product, website: 'https://example.invalid' },
    target: { ...saved.target, languages: ['en'], pain_points: ['保留痛点'] },
  }, null, 2)}\n`, 'utf8');
  await saveProfile(leadsFilePath, normalizeProfileInput({ ...PROFILE, regions: '北美，欧洲' }));
  saved = JSON.parse(await fs.readFile(configPath, 'utf8'));
  assert.deepEqual(saved.channels, ['zhihu']);
  assert.equal(saved.custom_note, 'keep me');
  assert.equal(saved.product.website, 'https://example.invalid');
  assert.deepEqual(saved.target.languages, ['en']);
  assert.deepEqual(saved.target.pain_points, ['保留痛点']);
  assert.deepEqual(saved.target.regions, ['北美', '欧洲']);
});

test('profile save refuses to overwrite an invalid existing config', async (t) => {
  const dir = await directory(t);
  const leadsFilePath = path.join(dir, 'leads.json');
  const configPath = resolveConfigPath(leadsFilePath);
  await fs.writeFile(configPath, '{not json', 'utf8');
  const before = await fs.readFile(configPath, 'utf8');
  await assert.rejects(
    saveProfile(leadsFilePath, normalizeProfileInput(PROFILE)),
    error => error instanceof AcquisitionError && error.code === 'ACQ_CONFIG_INVALID',
  );
  assert.equal(await fs.readFile(configPath, 'utf8'), before);
});

test('acquisition prompt pins the shared data directory and requires loading the bundled skill', async (t) => {
  const dir = await directory(t);
  const leadsFilePath = path.join(dir, 'leads.json');
  const prompt = buildAcquisitionPrompt(leadsFilePath, normalizeProfileInput(PROFILE));
  assert.ok(prompt.includes('skill'));
  assert.ok(prompt.includes('demand-radar'));
  assert.ok(prompt.includes(JSON.stringify(dir)));
  assert.ok(prompt.includes(JSON.stringify(PROFILE.productName)));
  assert.ok(prompt.includes('不得伪造搜索结果'));
  assert.ok(prompt.includes('永不自动发送消息'));
  assert.ok(prompt.includes('不要向用户提问'));
});

test('runner saves the profile, creates a session, and marks completion with newly added leads', async (t) => {
  const dir = await directory(t);
  const leadsFilePath = path.join(dir, 'leads.json');
  await writeLeads(leadsFilePath, ['ld_a']);
  const store = createLeadStore(leadsFilePath);
  const sessions = new FakeSessions();
  const runner = createAcquisitionRunner({
    ctx: contextFor(sessions),
    leadsFilePath,
    store,
    logger: { warn() {} },
  });
  const started = await runner.start(PROFILE);
  assert.equal(started.run.phase, 'running');
  assert.match(started.run.sessionId, /^session-/);
  assert.ok(started.run.sessionTitle.startsWith('需求雷达获客 · '));
  assert.equal(started.run.productName, PROFILE.productName);
  assert.equal((await readProfile(leadsFilePath)).productName, PROFILE.productName);
  assert.deepEqual(sessions.creates, [{ cwd: dir }]);
  assert.equal(sessions.prompts.length, 1);
  assert.equal(sessions.prompts[0].request.mode, 'queue');
  assert.equal(sessions.prompts[0].request.content[0].type, 'text');
  assert.match(sessions.prompts[0].request.content[0].text, /加载技能 `demand-radar`/);
  assert.equal(sessions.renames.length, 1);
  assert.ok(sessions.renames[0].title.startsWith('需求雷达获客 · '));

  await assert.rejects(
    () => runner.start(PROFILE),
    error => error instanceof AcquisitionError && error.code === 'ACQ_RUN_ACTIVE',
  );
  await writeLeads(leadsFilePath, ['ld_a', 'ld_b', 'ld_c']);
  const session = sessions.agents.get(started.run.sessionId);
  session.agent.session.append('turn/end', { turn: 1, reason: { kind: 'completed' } });
  sessions.resolveIdle(started.run.sessionId);
  await settle(async () => (await runner.status()).run?.phase === 'completed');
  const done = await runner.status();
  assert.equal(done.run.phase, 'completed');
  assert.equal(done.run.newLeadCount, 2);
  assert.equal(done.run.error, null);
  assert.ok(done.run.finishedAt);
  assert.equal(done.profileError, null);

  const restarted = await runner.start({ ...PROFILE, productName: '第二轮产品' });
  assert.equal(restarted.run.phase, 'running');
  assert.notEqual(restarted.run.id, started.run.id);
});

test('runner reports prompt failures without claiming the task started', async (t) => {
  const dir = await directory(t);
  const leadsFilePath = path.join(dir, 'leads.json');
  await writeLeads(leadsFilePath, []);
  const store = createLeadStore(leadsFilePath);
  const sessions = new FakeSessions({ promptError: new Error('Select an available model before sending a message.') });
  const runner = createAcquisitionRunner({
    ctx: contextFor(sessions),
    leadsFilePath,
    store,
    logger: { warn() {} },
  });
  const started = await runner.start(PROFILE);
  assert.equal(started.run.phase, 'failed');
  assert.match(started.run.error, /Select an available model/);
  assert.equal(sessions.prompts.length, 1);
});

test('runner cancels a running session and records the aborted outcome', async (t) => {
  const dir = await directory(t);
  const leadsFilePath = path.join(dir, 'leads.json');
  await writeLeads(leadsFilePath, []);
  const store = createLeadStore(leadsFilePath);
  const sessions = new FakeSessions();
  const runner = createAcquisitionRunner({
    ctx: contextFor(sessions),
    leadsFilePath,
    store,
    logger: { warn() {} },
  });
  const started = await runner.start(PROFILE);
  const cancelled = await runner.cancel();
  assert.equal(cancelled.run.phase, 'cancelling');
  assert.deepEqual(sessions.cancels, [{ sessionId: started.run.sessionId }]);
  const session = sessions.agents.get(started.run.sessionId);
  session.agent.session.append('turn/end', { turn: 1, reason: { kind: 'aborted', reason: { kind: 'user' } } });
  sessions.resolveIdle(started.run.sessionId);
  await settle(async () => (await runner.status()).run?.phase === 'cancelled');
  assert.equal((await runner.status()).run.phase, 'cancelled');
});

test('acquisition HTTP endpoint is authenticated by its route and validates same-origin JSON actions', async (t) => {
  const state = {
    run: null,
    profile: PROFILE,
    profileError: null,
  };
  const calls = [];
  const runner = {
    async status() { return state; },
    async start(profile) {
      calls.push(['start', profile]);
      state.run = { id: 'run-1', phase: 'running' };
      return state;
    },
    async cancel() {
      calls.push(['cancel']);
      state.run = { id: 'run-1', phase: 'cancelling' };
      return state;
    },
  };
  const server = http.createServer(createAcquisitionHandler({ runner }));
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise(resolve => {
    server.close(resolve);
    server.closeAllConnections?.();
  }));
  const base = `http://127.0.0.1:${server.address().port}`;
  const endpoint = `${base}/api/dsh-demand-radar-workbench/acquisition`;
  const post = (body, headers = {}) => fetch(endpoint, {
    method: 'POST',
    headers: { Origin: base, 'Content-Type': 'application/json', ...headers },
    body: typeof body === 'string' ? body : JSON.stringify(body),
  });

  let response = await fetch(endpoint);
  assert.equal(response.status, 200);
  assert.equal((await response.json()).profile.productName, PROFILE.productName);
  response = await fetch(endpoint, { method: 'HEAD' });
  assert.equal(response.status, 200);
  assert.equal(await response.text(), '');

  response = await post({ action: 'start', profile: PROFILE });
  assert.equal(response.status, 200);
  assert.equal((await response.json()).run.phase, 'running');
  assert.equal(calls[0][0], 'start');
  assert.equal(calls[0][1].productName, PROFILE.productName);

  response = await post({ action: 'cancel' });
  assert.equal(response.status, 200);
  assert.equal((await response.json()).run.phase, 'cancelling');
  assert.equal(calls[1][0], 'cancel');

  response = await post({ action: 'start', profile: PROFILE }, { Origin: 'https://evil.example' });
  assert.equal(response.status, 403);
  assert.equal((await response.json()).error.code, 'ORIGIN_NOT_ALLOWED');
  response = await post({ action: 'explode' });
  assert.equal(response.status, 400);
  assert.equal((await response.json()).error.code, 'INVALID_ACTION');
  response = await post('{bad');
  assert.equal(response.status, 400);
  assert.equal((await response.json()).error.code, 'INVALID_JSON');
  response = await fetch(endpoint, { method: 'DELETE' });
  assert.equal(response.status, 405);
  assert.equal(response.headers.get('allow'), 'GET, HEAD, POST');
});
