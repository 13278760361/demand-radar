/**
 * Host half of the Demand Radar workbench.
 *
 * It exposes one authenticated, same-origin HTTP route and registers the
 * bundled Demand Radar skill for this plugin lifetime. The route reads and
 * writes exactly the designated local leads.json file.
 */
import { createRequestHandler } from './host/http.js';
import { createLeadStore } from './host/leads-store.js';
import { loadBundledSkill, workbenchDirectory } from './host/skill.js';
import os from 'node:os';
import path from 'node:path';

export const ROUTE_PATH = '/api/dsh-demand-radar-workbench/leads';

export const inject = ['webServer', 'skills'];

/**
 * Resolve the local demand-radar lead store used by this workbench.
 *
 * Priority:
 * 1. DEMANDRADAR_LEADS_PATH: absolute path to a leads.json file
 * 2. DEMANDRADAR_HOME: directory containing leads.json
 * 3. ~/.demandradar/leads.json
 *
 * @param {{ env?: NodeJS.ProcessEnv, homedir?: string }} [options]
 */
export function resolveLeadsPath({ env = process.env, homedir = os.homedir() } = {}) {
  const explicit = typeof env.DEMANDRADAR_LEADS_PATH === 'string'
    ? env.DEMANDRADAR_LEADS_PATH.trim()
    : '';
  if (explicit) return path.resolve(explicit);
  const home = typeof env.DEMANDRADAR_HOME === 'string' ? env.DEMANDRADAR_HOME.trim() : '';
  return path.resolve(home || path.join(homedir, '.demandradar'), 'leads.json');
}

/**
 * Register the workbench's local data route for this plugin lifetime.
 *
 * @param {import('@deepseek-ai/cordis').Context} ctx Host context.
 */
export function apply(ctx) {
  const store = createLeadStore(resolveLeadsPath());
  const handler = createRequestHandler({ store });
  const skill = loadBundledSkill(workbenchDirectory(import.meta.url));
  ctx.effect(
    () => ctx.webServer.register({
      kind: 'exact',
      path: ROUTE_PATH,
      auth: 'required',
      handler,
    }),
    'demand radar workbench: lead route',
  );
  ctx.effect(
    () => ctx.skills.register(skill.registration),
    'demand radar workbench: bundled skill',
  );
}
