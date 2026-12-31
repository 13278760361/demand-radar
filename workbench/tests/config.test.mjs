import assert from 'node:assert/strict';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { resolveLeadsPath } from '../index.js';

test('defaults to ~/.demandradar/leads.json', () => {
  const homedir = path.join(os.tmpdir(), 'demand-radar-home');
  assert.equal(
    resolveLeadsPath({ env: {}, homedir }),
    path.join(homedir, '.demandradar', 'leads.json'),
  );
});

test('DEMANDRADAR_HOME selects the directory containing leads.json', () => {
  const home = path.join(os.tmpdir(), 'my-demand-radar-workspace');
  assert.equal(
    resolveLeadsPath({ env: { DEMANDRADAR_HOME: ` ${home} ` }, homedir: os.homedir() }),
    path.join(home, 'leads.json'),
  );
});

test('DEMANDRADAR_LEADS_PATH selects an explicit file and takes priority', () => {
  const explicit = path.join(os.tmpdir(), 'custom-store', 'leads.json');
  assert.equal(
    resolveLeadsPath({
      env: { DEMANDRADAR_LEADS_PATH: explicit, DEMANDRADAR_HOME: path.join(os.tmpdir(), 'ignored') },
      homedir: os.homedir(),
    }),
    path.resolve(explicit),
  );
});
