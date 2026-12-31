import assert from 'node:assert/strict';
import { promises as fs } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import {
  LEAD_STATUSES,
  LeadStoreError,
  createLeadStore,
} from '../host/leads-store.js';

const FIXED_NOW = new Date(2026, 11, 31, 18, 20, 0, 0);
const LOCAL_STAMP = '2026-12-31 18:20';
const UTC_NOW = FIXED_NOW.toISOString().replace(/\.\d{3}Z$/, 'Z');

function makeLead(id, overrides = {}) {
  return {
    id,
    kind: 'demand',
    title: `线索 ${id}`,
    url: `https://example.org/posts/${id}`,
    url_raw: `https://example.org/posts/${id}`,
    snippet: '原文摘要：明确求推荐并给出预算。',
    author: '测试作者',
    author_url: '',
    published_at: '2026-12-01T00:00:00Z',
    source: 'zhihu',
    sources: ['zhihu'],
    language: 'zh',
    query: '测试查询',
    queries: ['测试查询'],
    query_ids: ['q_test'],
    contacts: {
      emails: ['public@example.org'],
      phones: [],
      wechat: [],
      telegram: [],
      whatsapp: [],
    },
    matched_keywords: ['眼镜'],
    matched_intent: ['求推荐'],
    score: 74,
    grade: 'A',
    score_reasons: ['命中高意向表达：求推荐'],
    review: {
      verdict: 'qualified',
      reason: '有明确购买信号',
      urgency: 'high',
      reply: '你好，看到你的需求。',
      reviewer: 'Demand Radar / lead',
      reviewed_at: '2026-12-20T00:00:00Z',
    },
    draft: '',
    draft_language: '',
    status: 'new',
    notes: '',
    enrichment: {},
    first_seen_at: '2026-12-19T03:59:54Z',
    last_seen_at: '2026-12-19T03:59:54Z',
    updated_at: '2026-12-19T04:00:42Z',
    score_updated_at: '2026-12-19T03:59:54Z',
    signals: {
      intent_points: 30,
      fit_points: 25,
      recency_points: 7,
      source_points: 7,
      contact_points: 0,
      penalty: 0,
      excluded: false,
    },
    ...overrides,
  };
}

function makeData(leads) {
  return {
    version: 1,
    leads,
    updated_at: '2026-12-19T04:01:47Z',
  };
}

async function setup(t, leads = [makeLead('ld_a'), makeLead('ld_b', { source: 'v2ex', score: 40, grade: 'C' })]) {
  const directory = await fs.mkdtemp(path.join(os.tmpdir(), 'dsh-demand-radar-'));
  t.after(() => fs.rm(directory, { recursive: true, force: true }));
  const filePath = path.join(directory, 'leads.json');
  const data = makeData(leads);
  await fs.writeFile(filePath, `${JSON.stringify(data, null, 2)}\n`, 'utf8');
  const store = createLeadStore(filePath, { now: () => new Date(FIXED_NOW.getTime()) });
  return { directory, filePath, data, store };
}

async function readJson(filePath) {
  return JSON.parse(await fs.readFile(filePath, 'utf8'));
}

test('readSnapshot returns the whole store, its revision, and the resolved source path', async (t) => {
  const { directory, filePath, data, store } = await setup(t);
  const snapshot = await store.readSnapshot();
  assert.equal(store.filePath, path.resolve(filePath));
  assert.equal(snapshot.leads.length, 2);
  assert.deepEqual(snapshot.leads, data.leads);
  assert.equal(snapshot.version, 1);
  assert.equal(snapshot.dataUpdatedAt, data.updated_at);
  assert.match(snapshot.revision, /^[a-f0-9]{64}$/);
  assert.equal(snapshot.file.path, path.resolve(filePath));
  assert.equal(snapshot.file.size, (await fs.stat(filePath)).size);
  assert.equal((await fs.readdir(directory)).filter(name => name.endsWith('.tmp')).length, 0);
});

test('status update rewrites only the selected status, timestamps, and root updated_at', async (t) => {
  const { directory, filePath, data, store } = await setup(t);
  const before = structuredClone(data);
  const result = await store.updateLead({ id: 'ld_a', status: 'contacted' });

  assert.equal(result.updatedLeadId, 'ld_a');
  assert.equal(result.leads.find(lead => lead.id === 'ld_a').status, 'contacted');
  const after = await readJson(filePath);
  assert.equal(after.version, 1);
  assert.equal(after.updated_at, UTC_NOW);
  assert.deepEqual(after.leads[1], before.leads[1]);

  const actualLead = structuredClone(after.leads[0]);
  assert.equal(actualLead.status, 'contacted');
  assert.equal(actualLead.updated_at, UTC_NOW);
  delete actualLead.status;
  delete actualLead.updated_at;
  const expectedLead = structuredClone(before.leads[0]);
  delete expectedLead.status;
  delete expectedLead.updated_at;
  assert.deepEqual(actualLead, expectedLead);
  assert.equal(await fs.readFile(filePath, 'utf8').then(text => text.endsWith('\n')), true);
  assert.deepEqual(await fs.readdir(directory), ['leads.json']);
});

test('append note keeps previous text, adds a local timestamp, and normalizes line endings', async (t) => {
  const { filePath, store } = await setup(t, [
    makeLead('ld_a', { notes: '旧备注\n第二行' }),
    makeLead('ld_b'),
  ]);
  await store.updateLead({ id: 'ld_a', note: '  第一次沟通\r\n对方要方案  ' });
  const after = await readJson(filePath);
  const notes = after.leads[0].notes;
  assert.equal(notes, `旧备注\n第二行\n[${LOCAL_STAMP}] 第一次沟通\n对方要方案`);
  assert.equal(after.leads[0].updated_at, UTC_NOW);

  await store.updateLead({ id: 'ld_a', status: 'replied', note: '对方回复了，约明天沟通。' });
  const second = await readJson(filePath);
  assert.equal(second.leads[0].status, 'replied');
  assert.equal(second.leads[0].notes, `${notes}\n[${LOCAL_STAMP}] 对方回复了，约明天沟通。`);
});

test('a note on a lead with no prior notes does not start with a blank line', async (t) => {
  const { filePath, store } = await setup(t);
  await store.updateLead({ id: 'ld_a', note: '仅一条新记录' });
  const after = await readJson(filePath);
  assert.equal(after.leads[0].notes, `[${LOCAL_STAMP}] 仅一条新记录`);
});

test('update validation rejects invalid payloads and leaves the file untouched', async (t) => {
  const { filePath, store } = await setup(t);
  const original = await fs.readFile(filePath);

  const cases = [
    [{ id: 'ld_a', status: 'unknown' }, 'INVALID_STATUS', 400],
    [{ id: 'ld_a', status: 42 }, 'INVALID_STATUS', 400],
    [{ id: 'ld_a', notes: 'not accepted' }, 'UNSUPPORTED_FIELD', 400],
    [{ id: 'ld_a' }, 'NOTHING_TO_UPDATE', 400],
    [{ id: '', status: 'new' }, 'LEAD_ID_REQUIRED', 400],
    [{ status: 'new' }, 'LEAD_ID_REQUIRED', 400],
    [null, 'INVALID_REQUEST', 400],
    [[], 'INVALID_REQUEST', 400],
    [{ id: 'ld_a', note: '' }, 'EMPTY_NOTE', 400],
    [{ id: 'ld_a', note: ' \n\t ' }, 'EMPTY_NOTE', 400],
    [{ id: 'ld_a', note: 42 }, 'INVALID_NOTE', 400],
    [{ id: 'ld_a', note: 'a'.repeat(1001) }, 'NOTE_TOO_LONG', 400],
    [{ id: 'ld_a', note: '😀'.repeat(1001) }, 'NOTE_TOO_LONG', 400],
    [{ id: 'ld_missing', status: 'contacted' }, 'LEAD_NOT_FOUND', 404],
  ];

  for (const [payload, code, status] of cases) {
    await assert.rejects(
      () => store.updateLead(payload),
      error => {
        assert.ok(error instanceof LeadStoreError);
        assert.equal(error.code, code);
        assert.equal(error.status, status);
        return true;
      },
    );
  }
  assert.deepEqual(await fs.readFile(filePath), original);
});

test('the maximum note length is accepted and statuses match demand-radar', async (t) => {
  const { filePath, store } = await setup(t);
  assert.deepEqual(LEAD_STATUSES, ['new', 'reviewing', 'contacted', 'replied', 'qualified', 'won', 'ignored']);
  await store.updateLead({ id: 'ld_a', status: 'qualified', note: 'a'.repeat(1000) });
  const after = await readJson(filePath);
  assert.equal(after.leads[0].notes, `[${LOCAL_STAMP}] ${'a'.repeat(1000)}`);
  assert.equal(after.leads[0].status, 'qualified');
});

test('in-process updates are serialized so no note is lost', async (t) => {
  const { filePath, store } = await setup(t);
  const updates = Array.from({ length: 12 }, (_, index) => store.updateLead({
    id: 'ld_a',
    note: `第 ${index + 1} 条`,
    ...(index === 11 ? { status: 'won' } : {}),
  }));
  await Promise.all(updates);
  const after = await readJson(filePath);
  for (let index = 1; index <= 12; index += 1) {
    assert.ok(after.leads[0].notes.includes(`[${LOCAL_STAMP}] 第 ${index} 条`));
  }
  assert.equal(after.leads[0].status, 'won');
  assert.equal(after.leads[0].notes.split('\n').length, 12);
});

test('a request applies to a fresh read after an external CLI-style replacement', async (t) => {
  const { directory, filePath, store } = await setup(t);
  const result = await store.updateLead({ id: 'ld_a', note: '工作台第一条' });
  assert.equal(result.leads[0].status, 'new');

  const externallyChanged = await readJson(filePath);
  externallyChanged.leads[1].title = '命令行刚更新的标题';
  externallyChanged.updated_at = '2026-12-31T10:00:00Z';
  const externalTemp = path.join(directory, 'external.tmp');
  await fs.writeFile(externalTemp, `${JSON.stringify(externallyChanged, null, 2)}\n`, 'utf8');
  await fs.rename(externalTemp, filePath);

  const second = await store.updateLead({ id: 'ld_a', status: 'reviewing' });
  assert.equal(second.leads[1].title, '命令行刚更新的标题');
  assert.equal(second.leads[0].status, 'reviewing');
  assert.match(second.leads[0].notes, /工作台第一条/);
  const after = await readJson(filePath);
  assert.equal(after.leads[1].title, '命令行刚更新的标题');
  assert.equal(after.leads[0].status, 'reviewing');
});

test('readSnapshot reflects later external changes instead of caching data', async (t) => {
  const { filePath, store } = await setup(t);
  const first = await store.readSnapshot();
  const changed = await readJson(filePath);
  changed.leads[0].notes = '外部修改';
  changed.updated_at = '2026-12-31T11:00:00Z';
  await fs.writeFile(filePath, `${JSON.stringify(changed, null, 2)}\n`, 'utf8');
  const second = await store.readSnapshot();
  assert.notEqual(first.revision, second.revision);
  assert.equal(second.leads[0].notes, '外部修改');
  assert.equal(second.dataUpdatedAt, '2026-12-31T11:00:00Z');
});

test('missing, malformed, and structurally invalid stores return explicit errors', async (t) => {
  const directory = await fs.mkdtemp(path.join(os.tmpdir(), 'dsh-demand-radar-bad-'));
  t.after(() => fs.rm(directory, { recursive: true, force: true }));

  const missing = createLeadStore(path.join(directory, 'missing.json'));
  await assert.rejects(() => missing.readSnapshot(), error => (
    error.code === 'LEADS_NOT_FOUND' && error.status === 404
  ));

  const malformedPath = path.join(directory, 'malformed.json');
  await fs.writeFile(malformedPath, '{not json', 'utf8');
  const malformed = createLeadStore(malformedPath);
  await assert.rejects(() => malformed.readSnapshot(), error => (
    error.code === 'LEADS_INVALID_JSON' && error.status === 422
  ));
  await assert.rejects(() => malformed.updateLead({ id: 'ld_a', status: 'new' }), error => (
    error.code === 'LEADS_INVALID_JSON' && error.status === 422
  ));

  const invalidPath = path.join(directory, 'invalid.json');
  await fs.writeFile(invalidPath, JSON.stringify({ version: 1, leads: 'nope' }), 'utf8');
  const invalid = createLeadStore(invalidPath);
  await assert.rejects(() => invalid.readSnapshot(), error => (
    error.code === 'LEADS_INVALID_DATA' && error.status === 422
  ));
});

test('createLeadStore refuses an empty path', () => {
  assert.throws(() => createLeadStore(''), TypeError);
});
